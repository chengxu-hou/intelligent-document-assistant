"""
LLM-based Tool Routing — 基于 LLM 的工具路由

里程碑意义: 从"关键词规则匹配"（app/skills/router.py）升级为
"LLM 自主决策"的工具路由。

流程:
  用户问题
    → LLM 查看全部工具定义（OpenAI Function Calling 格式）
    → 决定是否调用工具、调用哪个、传什么参数（tool_choice="auto"）
    → 执行工具，得到 Observation
    → LLM 基于 Observation 生成最终答案

与后续 ReAct Runtime 的关系:
  这里实现的是"单轮"工具路由 —— 只做一次工具决策。
  ReAct Runtime 把同样的机制放进循环（Thought → Action → Observation → Repeat），
  本模块的系统提示词会被 ReAct Runtime 复用。
"""

import json
from typing import Any, Dict, List, Optional

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from app.agent.registry import global_registry
from app.llm.model import llm

# Agent 系统提示词 — ReAct Runtime 也会复用这个提示词
AGENT_SYSTEM_PROMPT = (
    "You are an intelligent document assistant with access to tools. "
    "Decide whether a tool is needed to answer the user's question. "
    "If a tool result is provided, use it as the ground truth for your answer. "
    "Answer in the same language as the user's question. "
    "When citing retrieved document content, mention the source file name."
)


def _format_history(chat_history: Optional[List[Dict]]) -> str:
    """将最近的聊天记录格式化为文本（滑动窗口，保留最后 3 轮）"""
    if not chat_history:
        return ""

    lines = []
    for chat in chat_history[-3:]:
        lines.append(f"User: {chat['question']}")
        lines.append(f"Assistant: {chat['response']}")
    return "\n".join(lines) + "\n\n"


def _parse_args(name: str, args: Any) -> Dict:
    """解析 LLM 返回的工具参数

    langchain 通常已把 arguments 解析为 dict，
    但为兼容性，字符串形式的 JSON 也做一次解析。

    参数:
        name: 工具名称（用于错误信息）
        args: LLM 返回的参数（dict 或 JSON 字符串）

    返回:
        Dict: 解析后的参数字典

    异常:
        ValueError: 参数无法解析为 JSON
    """
    if isinstance(args, dict):
        return args
    if isinstance(args, str):
        try:
            return json.loads(args)
        except json.JSONDecodeError as e:
            raise ValueError(f"Tool '{name}' received invalid JSON args: {e}")
    return {}


def route_with_llm(
    question: str,
    chat_history: Optional[List[Dict]] = None
) -> Dict[str, Any]:
    """基于 LLM 的单轮工具路由

    参数:
        question: 用户问题
        chat_history: 会话历史列表，格式为
            [{"question": "...", "response": "...", "sources": [...]}, ...]

    返回:
        Dict: {
            "answer": 最终回答文本,
            "sources": 引用的文档来源列表,
            "tool_calls": 本次调用过的工具及参数列表
        }
    """
    # 1. 组装消息：系统提示 + 历史记录 + 用户问题
    history_text = _format_history(chat_history)
    messages = [
        SystemMessage(content=AGENT_SYSTEM_PROMPT),
        HumanMessage(content=f"{history_text}Question: {question}"),
    ]

    # 2. 第一次 LLM 调用：带上全部工具定义，由 LLM 决策
    response = llm.invoke(
        messages,
        tools=global_registry.get_openai_tools(),
    )

    tool_calls_log: List[Dict] = []
    sources: List[Dict] = []

    # 3. 如果 LLM 决定调用工具
    if response.tool_calls:
        # 把带 tool_calls 的 assistant 消息追加进对话（协议要求）
        messages.append(
            AIMessage(content=response.content, tool_calls=response.tool_calls)
        )

        # 逐个执行工具，结果以 ToolMessage 回传
        for call in response.tool_calls:
            name = call["name"]
            try:
                args = _parse_args(name, call.get("args"))
                observation = global_registry.execute(name, **args)

                # 收集 doc_search 的来源信息，便于展示引用
                if name == "doc_search" and isinstance(observation, list):
                    for item in observation:
                        sources.append({
                            "source": item.get("source", "Unknown"),
                            "page": item.get("page", "N/A"),
                        })

            except Exception as e:
                # 工具执行失败：把错误作为 Observation 交给 LLM，
                # 让它决定是重试、换工具还是直接答复
                observation = f"Tool '{name}' execution failed: {e}"

            tool_calls_log.append({"name": name, "args": args})
            messages.append(
                ToolMessage(
                    content=str(observation),
                    tool_call_id=call["id"],
                    name=name,
                )
            )

        # 4. 第二次 LLM 调用：基于 Observation 生成最终答案
        final_response = llm.invoke(messages)

        return {
            "answer": final_response.content,
            "sources": sources,
            "tool_calls": tool_calls_log,
        }

    # 4'. LLM 认为不需要工具，直接回答
    return {
        "answer": response.content,
        "sources": sources,
        "tool_calls": tool_calls_log,
    }


if __name__ == "__main__":
    # 演示两种路径：
    # 1. 需要工具（计算器） 2. 不需要工具（寒暄）
    test_cases = [
        "What is 15 * 4 + 8?",
        "Hello, how are you?",
    ]

    for q in test_cases:
        print("\n" + "=" * 60)
        print(f"Question: {q}")
        result = route_with_llm(q)
        print(f"Tool calls: {result['tool_calls']}")
        print(f"Answer: {result['answer'][:200]}")
