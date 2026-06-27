"""
Agent Tool 抽象基类

设计思路：
所有 Agent 可调用的工具都必须继承这个基类。每个 Tool 需要提供四个关键信息：
  1. name: 工具名称 — LLM 通过这个名字来发起调用
  2. description: 工具功能描述 — LLM 根据描述决定"什么时候该用这个工具"
  3. parameters: 参数的 JSON Schema — 告诉 LLM "需要传什么参数、什么类型"
  4. run(): 工具的执行逻辑 — Python 层面的实际工作

这样设计的原因是：
  - OpenAI Function Calling / Tool Calling API 要求工具定义是这种格式
  - 后续 Agent Runtime 可以直接把 tools 列表传给 LLM，LLM 返回 tool_calls
  - 新增工具只需继承 BaseTool，不改任何已有代码（开闭原则）
"""

from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseTool(ABC):
    """所有 Agent Tool 的抽象基类"""

    # === 子类必须设置这三个类属性 ===

    # 工具名称 — LLM 通过这个名字调用
    name: str = ""
    # 工具描述 — LLM 根据描述决定是否使用该工具
    description: str = ""
    # 参数的 JSON Schema — 告诉 LLM 需要传什么参数
    # 遵循 OpenAI Function Calling 的 JSON Schema 格式
    parameters: Dict = {
        "type": "object",
        "properties": {},
        "required": []
    }

    @abstractmethod
    def run(self, **kwargs) -> Any:
        """执行工具的核心逻辑

        每个子类必须实现这个方法。
        参数通过 **kwargs 传入，与 parameters 里定义的键对应。
        返回值会被 Agent 作为 Observation（观察结果）交给 LLM。

        返回:
            Any: 工具执行结果（字符串、字典、列表等均可）
        """
        pass

    def to_openai_format(self) -> Dict:
        """将 Tool 定义转换为 OpenAI Function Calling 格式

        OpenAI Chat Completion API 的 tools 参数要求这种格式：
        {
            "type": "function",
            "function": {
                "name": "...",
                "description": "...",
                "parameters": { ... }
            }
        }

        后续 Agent Runtime 会收集所有 Tool，用这个方法转成列表，
        放入 API 调用的 tools 参数中，LLM 就能知道有哪些工具可用。

        返回:
            Dict: 符合 OpenAI API 要求的 tool 定义
        """
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            }
        }

    def __repr__(self) -> str:
        """便于调试时查看工具信息"""
        return f"{self.__class__.__name__}(name='{self.name}')"
