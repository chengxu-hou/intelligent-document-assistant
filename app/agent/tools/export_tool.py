"""
ExportTool — 聊天记录导出工具

将现有的 ExportSkill 封装为 Agent Tool（Tool-as-Adapter 模式）。
当用户要求导出聊天记录（Markdown / JSON）时，LLM 可以调用此工具。

设计思路:
  - 与 SummaryTool 相同，直接复用已有 Skill 逻辑，不重复实现
  - 关键点: LLM 无法提供完整的聊天记录（它只看得见摘要后的历史），
    所以 chat_history 由 Agent Runtime 注入，或使用构造时传入的默认值，
    LLM 只需要提供 export_type 参数。

  导出格式:
    - markdown: outputs/chat_<时间戳>.md
    - json:     outputs/chat_<时间戳>.json
"""

from typing import Any, Dict, List, Optional

from app.agent.base_tool import BaseTool
from app.skills.export_skill import ExportSkill


class ExportTool(BaseTool):
    """聊天记录导出工具 — 将对话历史导出为 Markdown 或 JSON 文件"""

    name: str = "export"

    description: str = (
        "将当前聊天记录导出为文件。"
        "当用户要求'导出''保存聊天记录''export'时使用此工具。"
        "输入：导出格式（markdown 或 json）；输出：导出结果与文件路径。"
        "注意：chat_history 参数由 Agent Runtime 自动注入，无需提供。"
    )

    parameters: Dict = {
        "type": "object",
        "properties": {
            "export_type": {
                "type": "string",
                "enum": ["markdown", "json"],
                "description": "导出格式：markdown 导出为 .md 文件，json 导出为 .json 文件"
            }
        },
        "required": ["export_type"]
    }

    def __init__(self, chat_history: Optional[List[Dict]] = None):
        """初始化导出工具

        参数:
            chat_history: 可选的默认聊天记录。Agent Runtime 可在
                每次会话时通过 run(chat_history=...) 注入最新记录，
                未注入时使用此默认值。
        """
        # 默认聊天记录 — 供 run() 在未收到 chat_history 时兜底
        self._chat_history = chat_history or []

    def run(
        self,
        export_type: str,
        chat_history: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """执行聊天记录导出

        参数:
            export_type: 导出格式，'markdown' 或 'json'
            chat_history: 要导出的聊天记录列表，格式为
                [{"question": "...", "response": "..."}, ...]
                未提供时使用构造时设置的默认记录。

        返回:
            Dict: {"answer": 导出结果描述, "sources": []}
        """
        try:
            # 优先使用调用方注入的聊天记录，否则用默认值
            history = chat_history if chat_history is not None else self._chat_history

            # 委托给 ExportSkill 执行实际的文件写入
            skill = ExportSkill(export_type)
            return skill.run(history)
        except Exception:
            # 导出失败时返回错误信息，让 LLM 可以感知并向用户说明
            return {
                "answer": "抱歉，导出失败，请检查导出格式是否正确。",
                "sources": []
            }
