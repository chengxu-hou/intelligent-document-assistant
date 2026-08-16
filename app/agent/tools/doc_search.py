"""
DocSearchTool — 文档检索工具

将现有的 RAG 检索封装为 Agent Tool（Milestone 3 起升级为混合检索：
向量语义 + BM25 词法 + RRF 融合排序）。
当 LLM 需要回答关于已上传文档的问题时，
通过 Tool Calling 调用此工具，从知识库中检索相关文档片段。

工作流程:
  LLM 判断需要查文档
    → 调用 DocSearchTool(query="用户的问题")
    → 工具执行混合检索（稠密 + 稀疏 + RRF 融合）
    → 返回相关文档片段列表（含内容和来源）
    → LLM 根据 Observation 生成最终答案

设计思路:
  这个工具是"RAG 检索"的 Tool 化封装。
  原本 RAG 流程是：用户问题 → 检索 → LLM 回答，
  现在变成：Agent(LLM) → 决定检索 → 调用 Tool → 观察结果 → 继续推理。
  这为后续 ReAct 循环提供了第一个可用的工具。
"""

from typing import Any, Dict, List

from app.agent.base_tool import BaseTool
from app.rag.retriever import get_hybrid_retriever


class DocSearchTool(BaseTool):
    """文档检索工具 — 从知识库中检索与问题相关的文档片段"""

    name: str = "doc_search"

    description: str = (
        "从已上传的文档知识库中检索与用户问题最相关的文档片段。"
        "当你需要回答关于文档内容的问题，或者需要引用文档原文来支持回答时，使用此工具。"
        "输入：用户问题；输出：相关文档片段列表（包含内容和来源）。"
    )

    # 参数 JSON Schema — 遵循 OpenAI Function Calling 格式
    # 告诉 LLM 需要传什么参数
    parameters: Dict = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "用户的原始问题或搜索关键词，用于在文档知识库中进行混合检索(向量语义 + BM25 词法)"
            }
        },
        "required": ["query"]
    }

    # 每次检索返回的文档块数量
    k: int = 3

    def run(self, query: str) -> List[Dict[str, str]]:
        """执行混合检索

        接收用户问题，从 ChromaDB 知识库中检索最相关的 k 个文档片段。
        结果按相关度降序排列。

        Milestone 3 升级: 从纯向量检索改为混合检索 ——
          稠密(向量语义) + 稀疏(BM25 词法) + RRF 融合排序。
        精确术语(如 "GPT-4o")现在也能靠词法侧命中, 而不再依赖语义向量。

        参数:
            query: 用户的问题

        返回:
            List[Dict]: 检索结果列表，每项包含:
                - content (str): 文档片段原文
                - source (str): 来源文件名
                - page (str, 可选): 页码（如果文档有分页信息）
            如果知识库为空或检索失败，返回空列表。
        """
        try:
            # 构建混合检索器（从持久化目录加载向量库, 同时构建 BM25 索引）
            hybrid = get_hybrid_retriever()

            # 混合检索返回 {content, source, page?, score}, 按融合得分降序
            results = hybrid.retrieve(query, k=self.k)

            # 只保留工具契约字段: 去掉内部 score, 保持 LLM 可见的输出格式不变
            # (变的只是排序质量, 而不是输出协议)
            return [
                {key: r[key] for key in ("content", "source", "page") if key in r}
                for r in results
            ]

        except Exception:
            # 知识库为空（尚未上传文档或构建向量库）时，
            # ChromaDB 会抛出异常。这里捕捉异常并返回空列表，
            # 而不是直接抛给 Runtime。
            #
            # 这样 LLM 可以感知到"没有找到相关内容"，
            # 然后尝试其他策略（如告诉用户先上传文档）。
            return []
