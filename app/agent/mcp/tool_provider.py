"""
MCP Tool Provider — 把远端 MCP 工具适配为 Agent 可调用的 BaseTool

职责(Milestone 2 · MCP Tool Provider):
  - 从 MCPClient 的工具列表中, 为每个远端工具动态生成 BaseTool 适配器
  - 支持批量注册进 ToolRegistry, 让 Agent Runtime 零改动使用外部工具

为什么能做到"零改动":
  远端工具与 BaseTool 的信息结构天然一致——
    MCP tools/list 返回: {name, description, inputSchema}
    BaseTool 三件套:    name / description / parameters(JSON Schema)
  因此只需把 inputSchema 直接映射为 parameters,
  再用 type() 动态生成 BaseTool 子类, run() 转发 tools/call 即可。

开闭原则的体现:
  Agent Runtime / ToolRegistry / LLM 都不需要知道工具来自本地还是远端。
  新增 MCP server 只需新建 MCPToolProvider 并注册, 不改任何已有代码。

用法:
    client = MCPClient("mock", sys.executable, ["-c", server_script])
    provider = MCPToolProvider(client)
    provider.register_to(registry)          # 全部远端工具进入 Registry
    runtime = ReActAgentRuntime(registry=registry)
    result = runtime.run("2 + 40 = ?")      # LLM 可自由选择远端工具

注意:
  - provider 生命周期内不要关闭 client(关闭后无法重连)
  - 工具名冲突(与已注册工具同名)时 register 抛 ValueError,
    可用 prefix 参数为整个 server 的工具加前缀
"""

from typing import Any, Dict, List

from app.agent.base_tool import BaseTool
from app.agent.mcp.client import MCPClient
from app.agent.registry import ToolRegistry, global_registry

# inputSchema 缺失时使用的兜底 schema(与 BaseTool 默认一致)
_DEFAULT_SCHEMA: Dict = {
    "type": "object",
    "properties": {},
    "required": [],
}


def _adapt_tool(client: MCPClient, tool_def: Dict, prefix: str = "") -> BaseTool:
    """把单个远端工具定义适配为一个 BaseTool 实例

    实现要点:
      - 用 type() 动态创建 BaseTool 子类(类名带 server 与工具名, 便于调试)
      - run() 闭包捕获 client 与远端工具名, 调用时转发 tools/call
      - 工具参数直接传字典: LLM 传 {a: 2, b: 40} → tools/call 原样转发

    参数:
        client: 已连接的 MCPClient
        tool_def: tools/list 返回的单个工具定义
        prefix: 工具名前缀(避免与已有工具冲突)

    返回:
        BaseTool: 适配完成的工具实例
    """
    remote_name = tool_def.get("name", "")
    if not remote_name:
        raise ValueError(f"Tool definition missing 'name': {tool_def}")

    name = f"{prefix}{remote_name}" if prefix else remote_name
    schema = tool_def.get("inputSchema") or {}
    parameters = {
        "type": "object",
        "properties": schema.get("properties") or {},
        "required": schema.get("required") or [],
    }

    def run(_self, **kwargs: Any) -> Any:
        # 转发给远端 server; kwargs 即 LLM 传入的参数(符合 inputSchema)
        return client.call_tool(remote_name, kwargs)

    # type() 动态创建子类: name/description/parameters 是 BaseTool 的类属性,
    # run 是实例方法 —— 生成的对象与手写工具完全同构, Registry 无差别对待
    tool_cls = type(
        f"MCPTool_{client.name}_{remote_name}",
        (BaseTool,),
        {
            "name": name,
            "description": tool_def.get("description") or "",
            "parameters": parameters,
            "run": run,
        },
    )
    return tool_cls()


class MCPToolProvider:
    """MCP 工具提供者 — 把一个 MCP server 的全部工具批量接入 Agent

    职责:
      - 惰性构建: 首次 build_tools() 时确保 client 已连接并生成全部适配器
      - 批量注册: register_to() 把全部工具一次性注册进 Registry
    """

    def __init__(self, client: MCPClient, prefix: str = ""):
        """初始化提供者

        参数:
            client: 已配置(不必已连接)的 MCPClient
            prefix: 工具名前缀, 用于避免与已有工具重名
        """
        self._client = client
        self._prefix = prefix
        self._adapted: List[BaseTool] = None  # 惰性缓存: 每个 server 只适配一次

    def _ensure_connected(self) -> None:
        """确保 client 已连接且工具列表已拉取"""
        if not self._client._connected:
            self._client.connect()
        if not self._client.tools:
            self._client.tools = self._client.list_tools()

    def build_tools(self) -> List[BaseTool]:
        """生成全部远端工具的 BaseTool 适配器(惰性, 只构建一次)

        返回:
            List[BaseTool]: 每个远端工具对应一个适配器
        """
        if self._adapted is None:
            self._ensure_connected()
            self._adapted = [
                _adapt_tool(self._client, tool_def, self._prefix)
                for tool_def in self._client.tools
            ]
        return list(self._adapted)

    def register_to(self, registry: ToolRegistry = None) -> ToolRegistry:
        """把全部远端工具注册进 Registry

        参数:
            registry: 目标 Registry, 缺省为全局单例 global_registry

        返回:
            ToolRegistry: 注册完成后的 Registry

        异常:
            ValueError: 与已注册工具重名(可用 prefix 解决)
        """
        # 注意: 不能用 `registry or global_registry`
        # (ToolRegistry 定义了 __len__, 空注册表 bool() 为 False ——
        #  与 register_builtin_tools 里修复过的同一个陷阱)
        registry = registry if registry is not None else global_registry

        for tool in self.build_tools():
            registry.register(tool)

        return registry
