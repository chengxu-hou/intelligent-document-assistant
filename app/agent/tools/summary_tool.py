"""
SummaryTool — 文档摘要工具

将现有的 SummarySkill 封装为 Agent Tool。
当用户明确要求总结文档内容时，LLM 可以调用此工具生成摘要。

与 DocSearchTool 的区别:
  - DocSearchTool 返回原始文档片段，LLM 自己推理答案
  - SummaryTool 返回 LLM 生成的摘要，适合"总结一下这篇文章"这类需求
"""

from typing import Any, Dict

from app.agent.base_tool import BaseTool
from app.skills.summary_skill import SummarySkill


class SummaryTool(BaseTool):
    """文档摘要工具 — 对文档内容进行智能摘要"""

    name: str = "summary"

    description: str = (
        "对已上传文档中与查询相关的内容进行摘要总结。"
        "当用户要求'总结''概括''归纳'文档内容时使用此工具。"
        "输入：要总结的主题或问题；输出：一段清晰的摘要文字。"
    )

    parameters: Dict = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "要总结的主题或问题，用于定位文档中的相关内容"
            }
        },
        "required": ["query"]
    }

    def run(self, query: str) -> str:
        """执行文档摘要

        内部委托给 SummarySkill 执行检索+摘要流程：
          1. 根据 query 检索最相关的文档片段
          2. 将片段拼接为 context
          3. 调用 LLM 生成摘要

        参数:
            query: 要总结的主题

        返回:
            str: 摘要文字
        """
        try:
            skill = SummarySkill()
            result = skill.run(query)
            return result.get("answer", "摘要生成失败")
        except Exception:
            return "抱歉，摘要生成失败，请确认是否已上传文档。"
