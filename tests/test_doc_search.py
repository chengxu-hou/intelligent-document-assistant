# DocSearchTool 集成测试 — 混合检索接入 Agent 工具 (Milestone 3, Commit 5/7)
# 完全离线: mock 掉 get_hybrid_retriever / Chroma, 不触真实向量库与 API
import unittest
from unittest import mock

from app.agent.tools.doc_search import DocSearchTool
from app.rag.hybrid_retriever import HybridRetriever
from app.rag.retriever import get_hybrid_retriever
from app.rag.rrf import rrf_fusion


class FakeHybrid:
    """模拟 HybridRetriever: 记录调用参数, 返回预置结果。"""

    def __init__(self, results=None):
        self._results = results or []
        self.calls = []

    def retrieve(self, query, k=3):
        self.calls.append((query, k))
        return self._results


class TestDocSearchTool(unittest.TestCase):
    """DocSearchTool 使用混合检索的集成测试。"""

    def setUp(self):
        self.tool = DocSearchTool()

    def test_run_uses_hybrid_and_strips_score(self):
        """run() 调用混合检索, 输出契约不变: content/source/page, 无 score"""
        fake = FakeHybrid([
            {"content": "RRF 融合排序", "source": "report.md", "page": "2",
             "score": 0.98},
            {"content": "BM25 词法检索", "source": "report.md",
             "score": 0.016},   # 无 page 字段
        ])
        with mock.patch("app.agent.tools.doc_search.get_hybrid_retriever",
                        return_value=fake):
            results = self.tool.run("什么是 RRF?")

        # 调用参数透传: query + k
        self.assertEqual(fake.calls, [("什么是 RRF?", 3)])

        # 输出契约不变: 与旧版(纯向量)返回的字段完全一致, score 被剥离
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0], {"content": "RRF 融合排序",
                                      "source": "report.md", "page": "2"})
        # 无 page 元数据时不带 page 字段(保持旧行为)
        self.assertEqual(results[1], {"content": "BM25 词法检索",
                                      "source": "report.md"})

    def test_run_returns_empty_on_exception(self):
        """混合检索抛异常(空库)时返回 [], 不抛给 Runtime"""
        with mock.patch("app.agent.tools.doc_search.get_hybrid_retriever",
                        side_effect=RuntimeError("empty vector db")):
            results = self.tool.run("anything")

        self.assertEqual(results, [])


class TestGetHybridRetriever(unittest.TestCase):
    """get_hybrid_retriever() 集成入口的接线测试(替换 Chroma 依赖)。"""

    def test_builds_hybrid_with_rrf_fusion(self):
        """入口构建 HybridRetriever, 默认 fusion 为 rrf_fusion"""
        class FakeCollection:
            def get(self, include=None):
                return {"documents": [], "metadatas": []}

            def query(self, query_texts=None, n_results=None, include=None):
                raise RuntimeError("empty")

        # Chroma 构造已收敛到 vector_store.get_vector_store(), 故补丁点随接线一起移动
        with mock.patch("app.rag.vector_store.Chroma") as chroma_cls, \
             mock.patch("app.rag.vector_store.get_embeddings") as get_emb:
            # Chroma 实例的 _collection 是 from_chroma_store 的鸭子类型入口
            chroma_cls.return_value._collection = FakeCollection()
            hybrid = get_hybrid_retriever()

        # 接线正确: 使用同一持久化目录 + 默认 RRF 融合
        self.assertIsInstance(hybrid, HybridRetriever)
        self.assertIs(hybrid._fusion, rrf_fusion)
        get_emb.assert_called_once()


if __name__ == "__main__":
    unittest.main()
