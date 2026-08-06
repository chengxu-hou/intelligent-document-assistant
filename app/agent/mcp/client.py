"""
MCP Client — MCP 协议会话的高层客户端

职责(Milestone 2 · MCP Client):
  - 管理 MCP server 生命周期: connect() → 使用 → close()
  - 执行 MCP 握手: initialize 请求 → 校验响应 → initialized 通知
  - 拉取并缓存服务器工具列表(tools/list)
  - 调用远端工具(tools/call), 解析结构化结果为文本

数据流:
  Agent Runtime / Tool Provider
    → MCPClient.call_tool("mock_echo", {...})
      → MCPSession.request("tools/call", {...})   [protocol.py]
        → 子进程 stdin 写 JSON → server 处理 → stdout 回 JSON
      → 提取 content[] 中的文本
    → 字符串 Observation 交还给 Agent Runtime

错误处理策略(与项目其他工具保持一致):
  - 协议级错误(JSON-RPC error): 抛 MCPProtocolError, 调用方捕获
  - 工具级错误(isError=true): 返回错误文本而非抛异常,
    让 Agent 把结果作为 Observation 决定下一步
"""

from typing import Any, Dict, List, Optional

from app.agent.mcp.protocol import (
    METHOD_INITIALIZE,
    METHOD_INITIALIZED_NOTIFICATION,
    METHOD_TOOLS_CALL,
    METHOD_TOOLS_LIST,
    PROTOCOL_VERSION,
    MCPSession,
)


def _extract_text(result: Dict) -> str:
    """从 tools/call 响应中提取文本内容

    MCP 的响应 content 是结构化内容列表:
        [{"type": "text", "text": "..."}, ...]
    把全部 text 段拼接成一段文本, 作为 Observation 交给 LLM。
    非文本类型(如图像)暂不支持, 给出明确提示而不是静默丢弃。
    """
    parts: List[str] = []
    for item in result.get("content", []):
        if item.get("type") == "text":
            parts.append(item.get("text", ""))
        else:
            parts.append(f"[unsupported content type: {item.get('type')}]")
    return "\n".join(parts).strip()


class MCPClient:
    """一个 MCP server 的客户端封装

    用法:
        client = MCPClient("mock", sys.executable, ["-c", server_script])
        client.connect()                     # 握手 + 拉取工具列表
        client.tools                         # [{"name", "description", "inputSchema"}]
        result = client.call_tool("echo", {"text": "hi"})
        client.close()

    也支持上下文管理器:
        with MCPClient(...) as client:
            ...
    """

    def __init__(
        self,
        name: str,
        command: str,
        args: Optional[List[str]] = None,
        env: Optional[Dict[str, str]] = None,
        timeout: float = 10.0,
    ):
        """初始化客户端配置(不立即连接)

        参数:
            name: 服务器标识(用于日志与工具命名前缀)
            command: 启动命令(如 "python"、"npx")
            args: 启动参数
            env: 附加环境变量
            timeout: 请求响应超时秒数
        """
        self.name = name
        self._session = MCPSession(command, args, env, timeout)

        # 连接后填充的状态
        self.tools: List[Dict] = []          # 服务器工具列表(拉取自 tools/list)
        self.server_info: Optional[Dict] = None   # serverInfo(名称/版本)
        self.protocol_version: Optional[str] = None  # 协商后的协议版本
        self._connected = False

    # === 生命周期 ===

    def connect(self) -> "MCPClient":
        """建立连接并完成 MCP 握手

        握手流程(MCP 规范):
          1. 发 initialize 请求, 携带 clientInfo 与声明的协议版本
          2. 收响应: server 决定生效的协议版本, 返回自身 capabilities
          3. 发 notifications/initialized 通知, 告知握手完成
          4. 拉取工具列表并缓存

        握手失败时关闭会话并向上抛异常。
        """
        self._session.connect()
        try:
            result = self._session.request(METHOD_INITIALIZE, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},   # 本客户端暂无特殊能力
                "clientInfo": {
                    "name": "intelligent-document-assistant",
                    "version": "0.1.0",
                },
            })
            self.protocol_version = (result or {}).get("protocolVersion")
            self.server_info = (result or {}).get("serverInfo")
            # 通知 server 握手完成(通知无响应, 发完即返回)
            self._session.notify(METHOD_INITIALIZED_NOTIFICATION)
            # 拉取工具列表, 供 Tool Provider 后续适配
            self.tools = self.list_tools()
            self._connected = True
        except Exception:
            self._session.close()
            self._connected = False
            raise
        return self

    def close(self) -> None:
        """关闭连接(幂等)"""
        self._connected = False
        self._session.close()

    def __enter__(self) -> "MCPClient":
        return self.connect()

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # === 工具操作 ===

    def list_tools(self) -> List[Dict]:
        """向服务器请求工具列表

        返回:
            List[Dict]: [{"name", "description", "inputSchema"}, ...]
        """
        result = self._session.request(METHOD_TOOLS_LIST)
        return (result or {}).get("tools", [])

    def call_tool(self, name: str, arguments: Optional[Dict] = None) -> str:
        """调用远端工具

        参数:
            name: 工具名称(来自 list_tools)
            arguments: 工具参数(符合 inputSchema 的 JSON 对象)

        返回:
            str: 工具的文本输出(作为 Observation 交给 LLM);
                工具内部错误(isError=true)时返回错误文本而非抛异常

        异常:
            MCPProtocolError: 协议级错误(未知方法等)
            MCPConnectionError: 连接已关闭 / 超时
        """
        result = self._session.request(METHOD_TOOLS_CALL, {
            "name": name,
            "arguments": arguments or {},
        })
        if result is None:
            raise MCPProtocolError(f"Empty response from tools/call for '{name}'")

        # 工具级错误: 返回错误文本, 由 Agent 决定重试/换工具/直接答复
        if result.get("isError"):
            return _extract_text(result) or f"MCP tool '{name}' failed (isError)"

        return _extract_text(result)
