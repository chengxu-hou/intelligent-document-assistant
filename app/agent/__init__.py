"""
Agent 模块 — 提供 Agent Runtime 和 Tool 系统

该模块实现 ReAct (Reasoning + Acting) Agent 循环，
让 LLM 能够自主规划、调用工具、观察结果并给出最终答案。

模块结构:
    base_tool.py    - Tool 抽象基类
    registry.py     - Tool 注册中心
    runtime.py      - Agent 运行循环（后续实现）
    tools/          - 内置工具集合
"""

from app.agent.base_tool import BaseTool
from app.agent.registry import ToolRegistry, global_registry
from app.agent.tools import CalculatorTool, DocSearchTool, SummaryTool
