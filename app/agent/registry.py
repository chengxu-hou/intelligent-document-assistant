"""
Tool Registry — 工具注册中心

职责：
  1. 管理所有可用的 Agent Tool 实例
  2. 提供工具注册/注销/查询能力
  3. 批量导出 OpenAI Function Calling 格式的工具定义
  4. 根据工具名称路由调用到对应的 Tool.run()

设计思路：
  Registry 是所有 Tool 的中央管理器。
  LLM 不直接知道每个 Tool 的细节，而是通过 Registry 获取全部工具列表，
  决定用哪个工具后，再通过 Registry 执行。

    注册: registry.register(MyTool())
    查询: registry.get_openai_tools()  → 传给 LLM 的 tools 参数
    执行: registry.execute("tool_name", **kwargs)  → 调用对应工具

  这样设计的好处：
  - 新增工具只需实例化并注册，不改任何已有代码（开闭原则）
  - 运行时可以动态添加/移除工具（如根据用户配置启用不同工具集）
  - LLM 调用和工具执行之间由 Registry 解耦
"""

from typing import Any, Dict, List, Optional
from app.agent.base_tool import BaseTool


class ToolRegistry:
    """工具注册中心 — 管理所有可用 Tool 的注册、查询和执行"""

    def __init__(self):
        # 内部存储：name -> tool 实例
        self._tools: Dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """注册一个工具到注册中心

        参数:
            tool: BaseTool 的子类实例，必须已设置 name 和 description

        异常:
            ValueError: 如果工具 name 为空，或该名称已被注册
        """
        if not tool.name:
            raise ValueError(f"Tool {tool.__class__.__name__} has an empty 'name' attribute")

        if tool.name in self._tools:
            raise ValueError(f"Tool with name '{tool.name}' is already registered")

        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        """从注册中心移除一个工具

        参数:
            name: 要移除的工具名称

        异常:
            KeyError: 如果该名称未注册
        """
        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered")

        del self._tools[name]

    def get(self, name: str) -> Optional[BaseTool]:
        """根据名称获取工具实例

        参数:
            name: 工具名称

        返回:
            BaseTool 实例，如果未找到则返回 None
        """
        return self._tools.get(name)

    def list_tools(self) -> List[BaseTool]:
        """返回所有已注册的工具实例列表

        返回:
            List[BaseTool]: 已注册的所有工具
        """
        return list(self._tools.values())

    def get_openai_tools(self) -> List[Dict]:
        """将所有已注册的工具转换为 OpenAI Function Calling 格式

        这个方法的输出会直接作为 LLM API 调用中的 tools 参数。
        LLM 根据这个列表知道有哪些工具可用，以及如何调用它们。

        返回:
            List[Dict]: 符合 OpenAI API 要求的 tools 参数列表
        """
        return [
            tool.to_openai_format()
            for tool in self._tools.values()
        ]

    def execute(self, name: str, **kwargs) -> Any:
        """根据名称执行工具

        这是 Registry 的核心执行方法。
        Agent Runtime 从 LLM 收到 tool_calls 后，调用此方法执行工具。

        参数:
            name: 工具名称（对应 LLM 返回的 function name）
            **kwargs: 工具参数（对应 LLM 返回的 function arguments）

        返回:
            Any: 工具执行结果

        异常:
            KeyError: 如果工具名称未注册
            Exception: 工具执行过程中的异常（由具体工具抛出）
        """
        tool = self._tools.get(name)

        if tool is None:
            raise KeyError(f"Tool '{name}' is not registered")

        return tool.run(**kwargs)

    def __len__(self) -> int:
        """返回已注册的工具数量"""
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        """检查工具是否已注册"""
        return name in self._tools


# 方便使用的全局单例
# 应用启动时初始化，所有模块共享同一个 Registry
global_registry = ToolRegistry()
