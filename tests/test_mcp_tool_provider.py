"""
MCP Tool Provider 单元测试

复用 test_mcp_client 的内嵌 mock MCP server(子进程),
验证"远端 MCP 工具 → BaseTool 适配 → ToolRegistry → Agent Runtime"完整链路。

运行方式:
    python -m unittest tests.test_mcp_tool_provider -v

测试覆盖:
    1. 适配器生成: 每个远端工具生成一个 BaseTool, 属性正确映射
    2. OpenAI 格式: to_openai_format() 输出可供 LLM 消费的工具定义
    3. 注册与执行: register_to() 后可通过 Registry 调用远端工具
    4. 端到端集成: ReAct Runtime 零改动即可调用 MCP 工具完成推理
    5. 前缀: 工具名冲突时用 prefix 区分
    6. 重名冲突: 直接注册同名工具 → ValueError
"""

import sys
import unittest
from unittest.mock import MagicMock

from langchain_core.messages import AIMessage

from app.agent.mcp.client import MCPClient
from app.agent.mcp.tool_provider import MCPToolProvider
from app.agent.registry import ToolRegistry
from app.agent.agent_runtime import ReActAgentRuntime
from tests.test_agent_runtime import _tool_call_message
from tests.test_mcp_client import MOCK_SERVER_SCRIPT


def _mock_client() -> MCPClient:
    """构造连接到内嵌 mock server 的客户端(未 connect)"""
    return MCPClient("mock", sys.executable, ["-c", MOCK_SERVER_SCRIPT])


class TestMCPToolProvider(unittest.TestCase):
    """MCP 工具适配与注册测试"""

    def test_build_tools_maps_attributes(self):
        """适配: 远端工具定义 → BaseTool 属性正确映射"""
        provider = MCPToolProvider(_mock_client())
        tools = provider.build_tools()

        self.assertEqual(len(tools), 3)

        # name / description 直接来自 tools/list
        by_name = {t.name: t for t in tools}
        self.assertIn("mock_echo", by_name)
        self.assertEqual(by_name["mock_echo"].description,
                         "Echo back the text argument")

        # inputSchema → parameters(JSON Schema 直接映射)
        self.assertEqual(by_name["mock_echo"].parameters["required"], ["text"])
        self.assertIn("text", by_name["mock_echo"].parameters["properties"])

    def test_to_openai_format(self):
        """适配器可转 OpenAI Function Calling 格式(LLM 可见)"""
        tool = MCPToolProvider(_mock_client()).build_tools()[0]
        fmt = tool.to_openai_format()

        self.assertEqual(fmt["type"], "function")
        self.assertEqual(fmt["function"]["name"], "mock_echo")
        self.assertEqual(fmt["function"]["parameters"]["type"], "object")

    def test_register_and_execute(self):
        """注册后通过 Registry 执行远端工具"""
        registry = ToolRegistry()
        MCPToolProvider(_mock_client()).register_to(registry)

        self.assertEqual(len(registry), 3)
        self.assertEqual(registry.execute("mock_echo", text="hello"),
                         "echo: hello")
        self.assertEqual(registry.execute("mock_add", a=2, b=40), "42")

    def test_is_error_tool_returns_text(self):
        """isError 工具: 返回错误文本, 由 LLM 作为 Observation 决策"""
        registry = ToolRegistry()
        MCPToolProvider(_mock_client()).register_to(registry)

        self.assertEqual(registry.execute("mock_fail"), "boom")

    def test_agent_runtime_end_to_end(self):
        """端到端: ReAct Runtime 零改动调用 MCP 工具完成推理

        证明 Agent Runtime / Registry / LLM 都不知道工具来自远端:
        与内置工具(如 calculator)的用法完全一致。
        """
        registry = ToolRegistry()
        MCPToolProvider(_mock_client()).register_to(registry)

        fake_llm = MagicMock()
        fake_llm.invoke.side_effect = [
            _tool_call_message("mock_add", {"a": 2, "b": 40}, "call_1"),
            AIMessage(content="The answer is 42."),
        ]

        result = ReActAgentRuntime(
            llm=fake_llm, registry=registry, max_iterations=3
        ).run("What is 2 + 40?")

        self.assertEqual(result["answer"], "The answer is 42.")
        self.assertEqual(len(result["tool_calls"]), 1)
        self.assertEqual(result["tool_calls"][0]["name"], "mock_add")
        self.assertEqual(result["trace"][0]["tool_calls"][0]["observation"], "42")

    def test_prefix_avoids_name_collision(self):
        """前缀: 同名工具用前缀区分, 注册不冲突"""
        registry = ToolRegistry()
        MCPToolProvider(_mock_client(), prefix="ext_").register_to(registry)

        self.assertIn("ext_mock_echo", registry)
        self.assertEqual(registry.execute("ext_mock_echo", text="hi"),
                         "echo: hi")

    def test_duplicate_name_raises(self):
        """重名冲突: 与已注册工具同名 → 注册时 ValueError(不静默覆盖)"""
        registry = ToolRegistry()

        # 模拟已有同名工具(如另一个 MCP server 已注册过 mock_echo)
        from app.agent.base_tool import BaseTool

        class FakeEcho(BaseTool):
            name = "mock_echo"
            description = "already registered"

            def run(self, **kwargs):
                return "fake"

        registry.register(FakeEcho())

        # 注册远端工具时触发冲突, 显式报错而非静默覆盖
        with self.assertRaises(ValueError):
            MCPToolProvider(_mock_client()).register_to(registry)

        # 冲突注册不破坏已有工具
        self.assertEqual(registry.execute("mock_echo"), "fake")


if __name__ == "__main__":
    unittest.main()
