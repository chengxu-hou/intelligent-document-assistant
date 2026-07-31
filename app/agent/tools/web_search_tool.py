"""
WebSearchTool — 联网搜索工具

为 Agent 提供实时信息检索能力，弥补两个 RAG 的盲区:
  1. 文档知识库之外的问题（如"今天新闻""最新版本号"）
  2. LLM 训练数据截止之后的新信息

设计思路:
  - 使用 DuckDuckGo Search (ddgs 库) — 免费、无需 API Key，
    适合学习项目，也演示了"工具可以对接任何外部服务"的思想
  - 返回结构化的 [{title, link, snippet}] 列表，
    方便 LLM 阅读并挑选可信来源，而不是只给一段摘要
  - 失败时返回错误信息字符串（而不是抛异常），
    让 LLM 感知"搜索失败"并转用其他策略（如告知用户）
"""

from typing import Any, Dict, List, Optional

from app.agent.base_tool import BaseTool


class WebSearchTool(BaseTool):
    """联网搜索工具 — 通过 DuckDuckGo 搜索实时信息"""

    name: str = "web_search"

    description: str = (
        "在互联网上搜索实时信息。"
        "当用户的问题涉及最新资讯、文档知识库之外的事实、"
        "或需要核实 LLM 训练数据之后的新信息时，使用此工具。"
        "输入：搜索关键词；输出：搜索结果列表（标题、链接、摘要）。"
    )

    parameters: Dict = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "要搜索的关键词或问题"
            },
            "max_results": {
                "type": "integer",
                "description": "返回的搜索结果数量上限，默认 5",
                "minimum": 1,
                "maximum": 10
            }
        },
        "required": ["query"]
    }

    def run(self, query: str, max_results: int = 5) -> Any:
        """执行联网搜索

        参数:
            query: 搜索关键词
            max_results: 结果数量上限（默认 5）

        返回:
            List[Dict]: 搜索结果列表，每项包含:
                - title (str): 结果标题
                - link (str): 结果链接
                - snippet (str): 结果摘要
            搜索失败时返回错误信息字符串。
        """
        try:
            # 限制结果数量，避免传给 LLM 的内容过大
            limit = max(1, min(int(max_results), 10))

            # 延迟导入：仅在此工具运行时才加载 ddgs，
            # 避免未安装 ddgs 时影响整个 agent 包的导入
            from ddgs import DDGS

            with DDGS() as ddgs:
                raw_results = list(
                    ddgs.text(
                        query,
                        max_results=limit
                    )
                )

            # 将原始结果规范化为统一结构
            results = []
            for item in raw_results:
                results.append({
                    "title": item.get("title", ""),
                    "link": item.get("href", ""),
                    "snippet": item.get("body", ""),
                })

            if not results:
                return "没有找到相关搜索结果，请尝试更换关键词。"

            return results

        except Exception as e:
            # 搜索失败（网络问题、限流等）时返回错误信息，
            # 由 LLM 决定如何向用户说明
            return f"搜索失败: {e}"
