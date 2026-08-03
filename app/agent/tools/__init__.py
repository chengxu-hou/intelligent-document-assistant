"""
Agent 内置工具包

通过 tools 包统一管理所有 Agent Tool 的导入与注册，
新增工具时只需: 1) 在此文件导出 2) 加入 register_builtin_tools()。

register_builtin_tools() 是 Agent Runtime 启动时的标准入口:
  Agent 启动 → register_builtin_tools() → LLM 看到全部工具 → 决策调用
"""

from app.agent.registry import ToolRegistry, global_registry
from app.agent.tools.calculator_tool import CalculatorTool
from app.agent.tools.doc_search import DocSearchTool
from app.agent.tools.export_tool import ExportTool
from app.agent.tools.summary_tool import SummaryTool
from app.agent.tools.web_search_tool import WebSearchTool

__all__ = [
    "CalculatorTool",
    "DocSearchTool",
    "ExportTool",
    "SummaryTool",
    "WebSearchTool",
]


def register_builtin_tools(registry: ToolRegistry = None) -> ToolRegistry:
    """将全部内置工具注册到 Registry

    默认注册到全局单例 global_registry；
    测试场景可传入独立的 ToolRegistry() 实例。

    参数:
        registry: 目标 Registry，缺省为全局单例

    返回:
        ToolRegistry: 注册完成后的 Registry
    """
    # 注意: 不能用 `registry or global_registry`
    # ToolRegistry 定义了 __len__，空注册表 bool() 为 False，
    # 会导致传入的独立实例被丢弃、误用全局单例（重复注册冲突）
    registry = registry if registry is not None else global_registry

    # 内置工具列表 — 新增工具时在此追加
    builtin_tools = [
        CalculatorTool(),
        DocSearchTool(),
        ExportTool(),
        SummaryTool(),
        WebSearchTool(),
    ]

    for tool in builtin_tools:
        registry.register(tool)

    return registry
