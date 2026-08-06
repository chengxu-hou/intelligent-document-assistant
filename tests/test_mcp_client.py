"""
MCP Client 单元测试

使用内嵌的 mock MCP server(独立子进程, 通过 stdio 通信),
不依赖任何真实 MCP server —— 本地离线即可复现, 适合学习与 CI。

运行方式:
    python -m unittest tests.test_mcp_client -v

测试覆盖:
    1. 握手: initialize → initialized 通知, 协商协议版本与 serverInfo
    2. tools/list: 拉取并缓存服务器工具列表
    3. tools/call 成功: 结构化 content 提取为文本 Observation
    4. 工具级错误(isError=true): 返回错误文本而非抛异常
    5. 协议级错误(未知方法): 抛 MCPProtocolError
    6. 连接关闭后调用: 抛 MCPConnectionError
"""

import json
import sys
import unittest

from app.agent.mcp.client import MCPClient
from app.agent.mcp.protocol import MCPConnectionError, MCPProtocolError

# === 内嵌 mock MCP server ===
# 通过 `python -c <script>` 启动为独立子进程, 用 stdin/stdout 与客户端交互。
# 注意: 使用 sys.stdin.buffer / sys.stdout.buffer 直接读写字节,
# 绕过 Windows 控制台编码检测, 保证 UTF-8 传输稳定。
MOCK_SERVER_SCRIPT = r"""
import json
import sys


def respond(msg):
    # MCP stdio transport: 每个 JSON 消息独占一行, 以换行分隔
    payload = json.dumps(msg, ensure_ascii=False) + "\n"
    sys.stdout.buffer.write(payload.encode("utf-8"))
    sys.stdout.buffer.flush()


def text_result(content, is_error=False):
    return {"content": [{"type": "text", "text": content}], "isError": is_error}


def error_response(rid, code, message):
    respond({"jsonrpc": "2.0", "id": rid,
             "error": {"code": code, "message": message}})


for raw_line in sys.stdin.buffer:
    line = raw_line.decode("utf-8").strip()
    if not line:
        continue
    msg = json.loads(line)

    if "id" not in msg:
        continue  # 客户端通知(notifications/*): 忽略即可

    rid, method = msg["id"], msg.get("method")

    if method == "initialize":
        respond({"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "mock-server", "version": "1.0.0"},
        }})
    elif method == "tools/list":
        respond({"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "mock_echo",
             "description": "Echo back the text argument",
             "inputSchema": {"type": "object",
                             "properties": {"text": {"type": "string"}},
                             "required": ["text"]}},
            {"name": "mock_add",
             "description": "Add two numbers",
             "inputSchema": {"type": "object",
                             "properties": {"a": {"type": "number"},
                                            "b": {"type": "number"}},
                             "required": ["a", "b"]}},
            {"name": "mock_fail",
             "description": "Always fails with isError",
             "inputSchema": {"type": "object", "properties": {}}},
        ]}})
    elif method == "tools/call":
        params = msg.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})
        if name == "mock_echo":
            respond({"jsonrpc": "2.0", "id": rid,
                     "result": text_result("echo: " + str(args.get("text", "")))})
        elif name == "mock_add":
            total = args.get("a", 0) + args.get("b", 0)
            respond({"jsonrpc": "2.0", "id": rid,
                     "result": text_result(str(total))})
        elif name == "mock_fail":
            respond({"jsonrpc": "2.0", "id": rid,
                     "result": text_result("boom", is_error=True)})
        else:
            error_response(rid, -32601, "Method not found: " + str(name))
    else:
        error_response(rid, -32601, "Method not found: " + str(method))
"""


def _mock_client() -> MCPClient:
    """构造连接到内嵌 mock server 的客户端(未 connect)"""
    return MCPClient("mock", sys.executable, ["-c", MOCK_SERVER_SCRIPT])


class TestMCPClient(unittest.TestCase):
    """MCP Client 握手 / 工具列表 / 工具调用测试"""

    def test_connect_handshake_and_server_info(self):
        """握手: initialize 响应中的 serverInfo 与协议版本被正确记录"""
        with _mock_client() as client:
            self.assertTrue(client._connected)
            self.assertEqual(client.server_info, {
                "name": "mock-server",
                "version": "1.0.0",
            })
            self.assertEqual(client.protocol_version, "2024-11-05")

    def test_list_tools_cached_on_connect(self):
        """tools/list: 连接后工具列表已拉取并缓存"""
        with _mock_client() as client:
            names = [t["name"] for t in client.tools]
            self.assertEqual(
                names, ["mock_echo", "mock_add", "mock_fail"])
            # 每个工具都带 inputSchema(供 Tool Provider 转 BaseTool 参数)
            self.assertIn("inputSchema", client.tools[0])

    def test_call_tool_success(self):
        """tools/call 成功: 结构化 content 提取为文本"""
        with _mock_client() as client:
            self.assertEqual(client.call_tool("mock_echo", {"text": "hello"}),
                             "echo: hello")
            self.assertEqual(client.call_tool("mock_add", {"a": 3, "b": 4}),
                             "7")

    def test_call_tool_is_error_returns_text(self):
        """工具级错误(isError=true): 返回错误文本, 不抛异常"""
        with _mock_client() as client:
            self.assertEqual(client.call_tool("mock_fail"), "boom")

    def test_unknown_tool_raises_protocol_error(self):
        """协议级错误: 未知方法 → JSON-RPC error → MCPProtocolError"""
        with _mock_client() as client:
            with self.assertRaises(MCPProtocolError) as ctx:
                client.call_tool("no_such_tool")
            self.assertEqual(ctx.exception.code, -32601)

    def test_connect_failure_with_bad_command(self):
        """连接失败: 命令不存在 → MCPConnectionError"""
        client = MCPClient("bad", "definitely-not-a-command")
        with self.assertRaises(MCPConnectionError):
            client.connect()

    def test_close_then_call_raises(self):
        """关闭后调用: 抛 MCPConnectionError(幂等 close 不报错)"""
        client = _mock_client()
        client.connect()
        client.close()
        client.close()  # 幂等
        with self.assertRaises(MCPConnectionError):
            client.call_tool("mock_echo", {"text": "x"})


if __name__ == "__main__":
    unittest.main()
