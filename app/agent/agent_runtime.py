"""
ReAct Agent Runtime — 推理-行动循环

里程碑意义: 把 routing.py 的"单轮工具路由"升级为"多轮推理循环"，
ReAct Runtime 完成整个 Milestone 1（Agent Runtime + Tool Calling）。

ReAct 流程:
  Thought（LLM 查看工具列表，决定是否调用、调用哪个、传什么参数）
    → Action（Runtime 执行工具调用，得到 Observation）
    → Observation（把结果作为 ToolMessage 喂回 LLM）
    → Repeat...
    → Final Answer（LLM 认为信息足够，不再调用工具，直接回答）

循环终止条件（双保险，防止无限循环）:
  1. 正常终止: LLM 的响应不包含 tool_calls → 该响应就是最终答案
  2. 兜底终止: 达到 max_iterations 上限 → 追加提示强制 LLM
     基于已有 Observation 总结出最终答案（不再允许调用工具）

与 routing.py 的关系:
  routing.py 只做"一次工具决策 + 一次答案生成"（单轮）；
  本模块把同样的 Tool Calling 机制放进循环，让 Agent 可以
  连续调用多个工具（如 先搜文档 → 再计算 → 最后总结），
  这是 ReAct 论文（Reasoning + Acting）的核心思想。

运行时上下文注入:
  LLM 无法提供的参数由 Runtime 补充。
  例如 ExportTool 需要完整的聊天记录才能导出文件，
  而 LLM 只能看到滑动窗口后的摘要历史，
  所以 Runtime 在每次会话开始时注入 chat_history。
"""

import json
from typing import Any, Dict, List, Optional

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from app.agent.registry import ToolRegistry, global_registry
from app.agent.routing import AGENT_SYSTEM_PROMPT, _format_history
from app.llm.model import llm

# ReAct 专用系统提示词 — 在原有 Agent 提示词基础上，
# 追加"可以多轮调用工具"的说明，让 LLM 知道这是一个循环而非单轮决策
REACT_SYSTEM_PROMPT = (
    AGENT_SYSTEM_PROMPT
    + " You may call tools multiple times, iteratively, "
      "until you have enough information to answer the user's question. "
      "Once you have enough information, give your final answer "
      "without further tool calls."
)

# 达到最大迭代次数时的强制总结提示
MAX_ITERATIONS_HINT = (
    "You have reached the maximum number of tool-calling steps. "
    "Based on the tool observations you already have, "
    "give your best final answer to the user's question now."
)


def _parse_args(name: str, args: Any) -> Dict:
    """解析 LLM 返回的工具参数

    langchain 通常已把 arguments 解析为 dict，
    但为兼容性，字符串形式的 JSON 也做一次解析。
    （与 routing.py 相同的逻辑，独立复制避免循环导入）

    参数:
        name: 工具名称（用于错误信息）
        args: LLM 返回的参数（dict 或 JSON 字符串）

    返回:
        Dict: 解析后的参数字典；解析失败时返回空 dict
        （调用方会看到空参数而不是崩溃）

    异常:
        ValueError: 参数无法解析为 JSON（由调用方捕获并转为 Observation）
    """
    if isinstance(args, dict):
        return args
    if isinstance(args, str):
        try:
            return json.loads(args)
        except json.JSONDecodeError as e:
            raise ValueError(f"Tool '{name}' received invalid JSON args: {e}")
    return {}


class ReActAgentRuntime:
    """ReAct 推理循环运行时 — Agent 的核心大脑

    职责:
      - 维护对话消息序列（含每轮工具的 Observation）
      - 循环驱动 LLM 决策与工具执行，直到给出最终答案
      - 收集引用来源（sources），供 UI 展示引用
      - 记录每一步的 trace，便于学习和调试

    用法:
        runtime = ReActAgentRuntime()          # 默认全局 registry + 全局 LLM
        result = runtime.run("What is 15*4+8?")

    返回结构:
        {
            "answer": 最终回答文本,
            "sources": 引用的文档来源列表,
            "tool_calls": 全部工具调用日志,
            "iterations": 实际执行的工具决策轮数,
            "truncated": 是否因达到 max_iterations 被强制终止,
            "trace": 每轮 Thought/Action/Observation 的完整记录
        }
    """

    def __init__(
        self,
        llm: Any = llm,
        registry: Optional[ToolRegistry] = None,
        max_iterations: int = 5,
    ):
        """初始化 ReAct Runtime

        参数:
            llm: LLM 实例（默认为全局 llm，测试时可注入 mock）
            registry: 工具注册中心（默认为全局单例，
                测试时可注入独立的 ToolRegistry()）
            max_iterations: 最大工具决策轮数（防止无限循环，
                ReAct 面试必问的防护机制）
        """
        self._llm = llm
        self._registry = registry or global_registry
        self.max_iterations = max_iterations

    def run(
        self,
        question: str,
        chat_history: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """执行一次 ReAct 推理循环

        参数:
            question: 用户问题
            chat_history: 会话历史列表，格式为
                [{"question": "...", "response": "...", "sources": [...]}, ...]

        返回:
            见类文档的返回结构说明
        """
        # ---- 1. 组装初始消息: 系统提示 + 历史 + 用户问题 ----
        history_text = _format_history(chat_history)
        messages = [
            SystemMessage(content=REACT_SYSTEM_PROMPT),
            HumanMessage(content=f"{history_text}Question: {question}"),
        ]

        # ---- 2. 运行时上下文注入: LLM 无法提供的参数由 Runtime 补充 ----
        # 例如 export 工具需要完整聊天记录才能导出文件，
        # 而 LLM 只能看到摘要后的历史，所以这里注入全量记录
        injections: Dict[str, Dict[str, Any]] = {}
        if chat_history is not None:
            injections["export"] = {"chat_history": chat_history}

        # 执行过程中累积的状态
        tool_calls_log: List[Dict] = []   # 全部工具调用日志（返回给调用方）
        sources: List[Dict] = []          # 引用来源（供 UI 展示）
        trace: List[Dict] = []            # 每轮循环的完整记录（教学/调试用）
        truncated = False                 # 是否因达到上限被强制终止

        # ---- 3. ReAct 主循环: Thought → Action → Observation ----
        for step in range(1, self.max_iterations + 1):

            # === Thought / Action: LLM 查看全部工具定义并决策 ===
            response = self._llm.invoke(
                messages,
                tools=self._registry.get_openai_tools(),
            )

            # === 正常终止条件: LLM 不再调用工具 → 这就是最终答案 ===
            if not response.tool_calls:
                return {
                    "answer": response.content or "",
                    "sources": sources,
                    "tool_calls": tool_calls_log,
                    "iterations": step - 1,
                    "truncated": truncated,
                    "trace": trace,
                }

            # 协议要求: 把带 tool_calls 的 AIMessage 原样追加进对话
            messages.append(
                AIMessage(content=response.content, tool_calls=response.tool_calls)
            )

            # === Action + Observation: 逐个执行工具，结果回传 LLM ===
            step_log: Dict[str, Any] = {"step": step, "tool_calls": []}

            for call in response.tool_calls:
                name = call["name"]
                # 解析参数失败时兜底为空 dict（比 routing.py 更稳健）
                args: Dict = {}

                try:
                    # 合并运行时注入参数（如 chat_history），LLM 参数优先
                    args = {
                        **injections.get(name, {}),
                        **(_parse_args(name, call.get("args")) or {}),
                    }
                    # 执行工具 —— Registry 按名称路由到对应的 Tool.run()
                    observation = self._registry.execute(name, **args)

                    # 收集 doc_search 的来源信息，便于展示引用
                    if name == "doc_search" and isinstance(observation, list):
                        for item in observation:
                            sources.append({
                                "source": item.get("source", "Unknown"),
                                "page": item.get("page", "N/A"),
                            })

                except Exception as e:
                    # 工具执行失败（未注册、参数错误、内部异常）:
                    # 把错误信息作为 Observation 交给 LLM，
                    # 让它决定是重试、换工具还是直接答复 —— 循环不中断
                    observation = f"Tool '{name}' execution failed: {e}"

                # 记录调用日志（返回给调用方）
                tool_calls_log.append({"name": name, "args": args})
                # 记录本轮 trace（教学/调试用）
                step_log["tool_calls"].append({
                    "name": name,
                    "args": args,
                    "observation": observation,
                })

                # 协议要求: 每个工具调用对应一条 ToolMessage，
                # tool_call_id 必须与 AIMessage.tool_calls 里的 id 一致
                messages.append(
                    ToolMessage(
                        content=str(observation),
                        tool_call_id=call["id"],
                        name=name,
                    )
                )

            trace.append(step_log)

        # ---- 4. 兜底终止: 达到 max_iterations，强制总结 ----
        # 追加提示并让 LLM 基于已有 Observation 生成最终答案。
        # 注意: 这次调用不带 tools，LLM 无法再调用工具，必然输出文本。
        messages.append(SystemMessage(content=MAX_ITERATIONS_HINT))
        final_response = self._llm.invoke(messages)
        truncated = True

        return {
            "answer": final_response.content or "",
            "sources": sources,
            "tool_calls": tool_calls_log,
            "iterations": self.max_iterations,
            "truncated": truncated,
            "trace": trace,
        }


# 便捷函数: 一行调用 ReAct Agent
# 使用全局 registry（需先调用 register_builtin_tools() 注册内置工具）
def run_agent(
    question: str,
    chat_history: Optional[List[Dict]] = None,
    max_iterations: int = 5,
) -> Dict[str, Any]:
    """便捷入口: 用默认 Runtime 执行一次 ReAct 循环

    参数:
        question: 用户问题
        chat_history: 会话历史列表（可选）
        max_iterations: 最大工具决策轮数（默认 5）

    返回:
        与 ReActAgentRuntime.run() 相同的返回结构
    """
    return ReActAgentRuntime(max_iterations=max_iterations).run(
        question,
        chat_history=chat_history,
    )


if __name__ == "__main__":
    # 演示: 注册内置工具后运行 ReAct 循环
    # 两个用例:
    #   1. 计算题（需要工具: 多轮决策能力）
    #   2. 寒暄（不需要工具: 直接回答）
    from app.agent.tools import register_builtin_tools

    register_builtin_tools()

    test_cases = [
        "What is 15 * 4 + 8?",
        "Hello, how are you?",
    ]

    for q in test_cases:
        print("\n" + "=" * 60)
        print(f"Question: {q}")
        result = run_agent(q)
        print(f"Iterations: {result['iterations']} (truncated={result['truncated']})")
        print(f"Tool calls: {result['tool_calls']}")
        print(f"Answer: {result['answer'][:300]}")
