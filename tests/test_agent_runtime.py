"""
ReAct Agent Runtime 单元测试

使用 mock LLM（unittest.mock.MagicMock + side_effect 脚本化返回），
不依赖真实 API —— 本地离线即可复现，适合学习与 CI。

运行方式:
    python -m unittest tests.test_agent_runtime -v

测试覆盖:
    1. 多轮 ReAct 循环: LLM 先调用工具 → 收到 Observation → 给出最终答案
    2. 消息协议: AIMessage(tool_calls) + 匹配 tool_call_id 的 ToolMessage
    3. 循环兜底: LLM 一直调用工具 → 达到 max_iterations 强制终止
    4. 工具失败: 未注册工具 → 错误作为 Observation 回传，循环继续
    5. 运行时注入: export 工具的 chat_history 由 Runtime 自动注入
"""

import unittest
from unittest.mock import MagicMock

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage

from app.agent.agent_runtime import ReActAgentRuntime
from app.agent.registry import ToolRegistry
from app.agent.tools import register_builtin_tools


def _tool_call_message(name: str, args: dict, call_id: str = "call_1") -> AIMessage:
    """构造一个"决定调用工具"的 AIMessage（OpenAI tool_calls 协议格式）"""
    return AIMessage(
        # content 不能为 None（当前 langchain 版本要求字符串），
        # 带 tool_calls 的消息 content 传空字符串即可
        content="",
        tool_calls=[
            {
                "name": name,
                "args": args,
                "id": call_id,
                "type": "tool_call",
            }
        ],
    )


class TestReActRuntime(unittest.TestCase):
    """ReAct Runtime 核心循环测试"""

    def setUp(self):
        # 每个测试使用独立的 Registry，避免污染全局单例
        self.registry = register_builtin_tools(ToolRegistry())

    def _runtime(self, fake_llm, max_iterations=3):
        return ReActAgentRuntime(
            llm=fake_llm,
            registry=self.registry,
            max_iterations=max_iterations,
        )

    def test_multi_step_loop(self):
        """多轮循环: 调用 calculator → 观察结果 → 最终答案"""
        fake_llm = MagicMock()
        fake_llm.invoke.side_effect = [
            _tool_call_message("calculator", {"expression": "15 * 4 + 8"}, "call_1"),
            AIMessage(content="The result is 68."),
        ]

        result = self._runtime(fake_llm).run("What is 15 * 4 + 8?")

        # 最终答案与循环轮数
        self.assertEqual(result["answer"], "The result is 68.")
        self.assertEqual(result["iterations"], 1)      # 1 轮工具决策 + 最终答案
        self.assertFalse(result["truncated"])          # 正常终止，未被截断

        # 工具调用日志
        self.assertEqual(len(result["tool_calls"]), 1)
        self.assertEqual(result["tool_calls"][0]["name"], "calculator")
        self.assertEqual(result["tool_calls"][0]["args"], {"expression": "15 * 4 + 8"})

        # trace 记录: 1 轮，含 Observation（计算器返回精确结果 "68"）
        self.assertEqual(len(result["trace"]), 1)
        obs = result["trace"][0]["tool_calls"][0]["observation"]
        self.assertEqual(obs, "68")

    def test_message_protocol(self):
        """消息协议: AIMessage(tool_calls) 原样追加 + 匹配 tool_call_id 的 ToolMessage"""
        fake_llm = MagicMock()
        fake_llm.invoke.side_effect = [
            _tool_call_message("calculator", {"expression": "1 + 1"}, "call_abc"),
            AIMessage(content="It is 2."),
        ]

        self._runtime(fake_llm).run("1 + 1?")

        # 检查第二次 LLM 调用收到的完整消息序列
        second_messages = fake_llm.invoke.call_args_list[1].args[0]
        self.assertIsInstance(second_messages[0], SystemMessage)   # 系统提示
        self.assertIsInstance(second_messages[2], AIMessage)       # 带 tool_calls 的 assistant 消息
        self.assertTrue(second_messages[2].tool_calls)             # 原样保留 tool_calls
        self.assertIsInstance(second_messages[3], ToolMessage)     # Observation 回传
        self.assertEqual(second_messages[3].tool_call_id, "call_abc")  # id 必须匹配
        self.assertEqual(second_messages[3].content, "2")          # 计算器执行结果

    def test_max_iterations_truncation(self):
        """兜底终止: LLM 一直要求调用工具 → 达到上限强制总结，循环不失控"""
        fake_llm = MagicMock()
        fake_llm.invoke.side_effect = [
            _tool_call_message("calculator", {"expression": "1 + 1"}, "call_a"),
            _tool_call_message("calculator", {"expression": "2 + 2"}, "call_b"),
            _tool_call_message("calculator", {"expression": "3 + 3"}, "call_c"),
            AIMessage(content="Forced summary answer."),
        ]

        result = self._runtime(fake_llm, max_iterations=3).run("test")

        # 3 轮后强制终止，返回总结答案
        self.assertTrue(result["truncated"])
        self.assertEqual(result["iterations"], 3)
        self.assertEqual(result["answer"], "Forced summary answer.")

        # LLM 共被调用 4 次: 3 次工具决策 + 1 次强制总结（不带 tools）
        self.assertEqual(fake_llm.invoke.call_count, 4)
        # 最后一次调用不带 tools 参数 —— 强制 LLM 输出文本而非再调工具
        last_kwargs = fake_llm.invoke.call_args_list[3].kwargs
        self.assertNotIn("tools", last_kwargs)

    def test_tool_failure_observation(self):
        """工具失败容错: 未注册工具 → 错误作为 Observation 回传，循环继续"""
        fake_llm = MagicMock()
        fake_llm.invoke.side_effect = [
            _tool_call_message("nonexistent_tool", {}, "call_err"),
            AIMessage(content="I could not find that tool, but here is my answer."),
        ]

        result = self._runtime(fake_llm).run("use a tool")

        # 循环未被中断，LLM 收到错误 Observation 后给出了最终答案
        self.assertEqual(result["answer"], "I could not find that tool, but here is my answer.")
        self.assertFalse(result["truncated"])

        # 第二次调用的消息里，ToolMessage 内容是错误信息而非崩溃
        second_messages = fake_llm.invoke.call_args_list[1].args[0]
        self.assertIsInstance(second_messages[3], ToolMessage)
        self.assertIn("execution failed", second_messages[3].content)

    def test_export_chat_history_injection(self):
        """运行时注入: export 工具的 chat_history 由 Runtime 注入，无需 LLM 提供"""
        fake_llm = MagicMock()
        fake_llm.invoke.side_effect = [
            _tool_call_message("export", {"export_type": "markdown"}, "call_export"),
            AIMessage(content="Export done."),
        ]

        chat_history = [
            {"question": "hi", "response": "hello"},
            {"question": "bye", "response": "goodbye"},
        ]

        result = self._runtime(fake_llm).run("导出聊天记录", chat_history=chat_history)

        self.assertEqual(result["answer"], "Export done.")
        # 导出工具执行成功 → Observation 是 {"answer": 完成信息, "sources": []}
        # （ExportTool 返回 dict，与返回字符串/列表的工具格式不同）
        obs = result["trace"][0]["tool_calls"][0]["observation"]
        self.assertIn("Export completed", obs["answer"])
        self.assertIn("outputs/", obs["answer"])   # 文件写入了 outputs/ 目录


if __name__ == "__main__":
    unittest.main()
