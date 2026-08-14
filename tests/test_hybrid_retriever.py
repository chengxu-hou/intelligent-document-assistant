# Hybrid 检索单元测试 — 完全离线, 无需 API / 无需真实向量库
import unittest

from app.rag.bm25_index import BM25IndexBuilder
from app.rag.hybrid_retriever import HybridRetriever, weighted_fusion


class FakeCollection:
    """同时模拟 Chroma Collection 的 get()(稀疏侧)与 query()(稠密侧)。"""

    def __init__(self, documents=None, metadatas=None, query_order=None,
                 distances=None, raise_on_query=False):
        self._documents = documents or []
        self._metadatas = metadatas or []
        # 模拟稠密检索的返回顺序与距离(默认按原顺序, 距离 = 下标)
        self._query_order = (query_order if query_order is not None
                             else list(range(len(self._documents))))
        self._distances = (distances if distances is not None
                           else [float(i) for i in range(len(self._documents))])
        self._raise_on_query = raise_on_query

    def get(self, include=None):
        return {
            "documents": self._documents,
            "metadatas": self._metadatas,
        }

    def query(self, query_texts=None, n_results=None, include=None):
        # 模拟空向量库抛异常(真实 Chroma 在空库时 query 会失败)
        if self._raise_on_query:
            raise RuntimeError("empty vector db")

        n = min(n_results or len(self._documents), len(self._documents))
        idx = self._query_order[:n]
        return {
            "documents": [[self._documents[i] for i in idx]],
            "metadatas": [[self._metadatas[i] for i in idx]],
            "distances": [[self._distances[i] for i in idx]],
        }


class TestHybridRetriever(unittest.TestCase):
    """混合检索器测试。

    语料: 3 块。查询 "waterfall" 只命中稀疏侧第 0 块;
    稠密侧默认按 [0,1,2] 顺序返回, 距离 0/1/2 → 相似度 1.0 / 0.5 / 1/3。
    由此融合得分可精确断言:
        doc0 = 0.5*1.0 + 0.5*1.0 = 1.0
        doc1 = 0.5*0.5 + 0      = 0.25
        doc2 = 0.5*(1/3) + 0    = 1/6
    """

    DOCUMENTS = [
        "The waterfall model is a sequential development process.",
        "Agile development emphasizes iterative delivery and feedback.",
        "本项目使用 BM25 算法进行关键词检索。",
    ]
    METADATAS = [
        {"source": "report.md", "page": 1},
        {"source": "report.md", "page": 2},
        {"source": "中文文档.md"},
    ]

    def setUp(self):
        self.collection = FakeCollection(self.DOCUMENTS, self.METADATAS)
        self.index = BM25IndexBuilder(self.collection)
        self.hybrid = HybridRetriever(self.collection, bm25_index=self.index)

    def test_fusion_merges_sorted_and_truncates(self):
        """两侧命中时按融合得分降序合并, 并截断到 k"""
        results = self.hybrid.retrieve("waterfall", k=2)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["content"], self.DOCUMENTS[0])
        self.assertEqual(results[0]["score"], 1.0)          # 0.5*1.0 + 0.5*1.0
        self.assertEqual(results[1]["content"], self.DOCUMENTS[1])
        self.assertEqual(results[1]["score"], 0.25)         # 0.5*0.5 + 0

    def test_same_chunk_deduped_once(self):
        """两侧同时命中的 chunk 只出现一次(按 content 去重)"""
        results = self.hybrid.retrieve("waterfall", k=3)

        self.assertEqual(len(results), 3)
        contents = [r["content"] for r in results]
        self.assertEqual(len(contents), len(set(contents)))  # 无重复

    def test_sparse_miss_falls_back_to_dense(self):
        """稀疏侧无命中时返回稠密结果(得分保留相似度语义)"""
        results = self.hybrid.retrieve("xyznotfound", k=3)

        self.assertEqual(len(results), 3)
        self.assertEqual(results[0]["content"], self.DOCUMENTS[0])
        self.assertEqual(results[0]["score"], 1.0)          # 距离 0 → 1/(1+0)

    def test_dense_failure_falls_back_to_sparse(self):
        """稠密侧抛异常(空库)时返回稀疏结果(得分保留 BM25 语义)"""
        collection = FakeCollection(self.DOCUMENTS, self.METADATAS,
                                    raise_on_query=True)
        hybrid = HybridRetriever(collection)

        results = hybrid.retrieve("waterfall", k=3)

        self.assertEqual(len(results), 1)                   # 仅第 0 块含 "waterfall"
        r = results[0]
        self.assertEqual(r["content"], self.DOCUMENTS[0])
        self.assertEqual(r["source"], "report.md")
        self.assertEqual(r["page"], "1")
        self.assertGreater(r["score"], 0)                   # 原始 BM25 得分

    def test_custom_fusion_replaces_default(self):
        """自定义 fusion 函数可完全替换默认融合策略"""
        hybrid = HybridRetriever(
            self.collection,
            bm25_index=self.index,
            fusion=lambda d, s, k: [{"content": "custom", "source": "s.md",
                                     "score": 1.0}],
        )
        results = hybrid.retrieve("waterfall", k=3)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["content"], "custom")

    def test_weights_change_ranking(self):
        """权重影响排序: 默认(0.5/0.5)时稀疏独家命中反超; 稠密加权时稠密第一"""
        # 查询 "算法" 仅稀疏侧命中第 2 块
        default = HybridRetriever(self.collection, bm25_index=self.index)
        results = default.retrieve("算法", k=3)
        # doc2 = 0.5*(1/3) + 0.5*1.0 = 0.667 > doc0 = 0.5*1.0 = 0.5
        self.assertEqual(results[0]["content"], self.DOCUMENTS[2])

        dense_heavy = HybridRetriever(
            self.collection, bm25_index=self.index,
            dense_weight=0.9, sparse_weight=0.1,
        )
        results = dense_heavy.retrieve("算法", k=3)
        # doc0 = 0.9*1.0 = 0.9 > doc2 = 0.9*(1/3) + 0.1*1.0 = 0.4
        self.assertEqual(results[0]["content"], self.DOCUMENTS[0])

    def test_result_format_matches_tool(self):
        """结果格式与 DocSearchTool 对齐: content/source/score + 可选 page"""
        results = self.hybrid.retrieve("waterfall", k=3)

        r = results[0]
        self.assertTrue({"content", "source", "score"}.issubset(set(r.keys())))
        self.assertEqual(r["source"], "report.md")
        self.assertEqual(r["page"], "1")                    # page 转为字符串

    def test_fused_scores_in_unit_range(self):
        """融合得分统一到 [0, 1] 量纲(归一化生效)"""
        results = self.hybrid.retrieve("waterfall", k=3)

        for r in results:
            self.assertGreaterEqual(r["score"], 0.0)
            self.assertLessEqual(r["score"], 1.0)

    def test_empty_collection_no_crash(self):
        """空 collection 构建后检索返回 [] 不崩溃"""
        hybrid = HybridRetriever(FakeCollection())
        self.assertEqual(hybrid.count, 0)
        self.assertEqual(hybrid.retrieve("anything", k=3), [])

    def test_from_chroma_store_entry_point(self):
        """from_chroma_store 接受带 _collection 的 store, 自动构建 BM25 索引"""
        class MockChroma:
            def __init__(self, collection):
                self._collection = collection

        store = MockChroma(self.collection)
        hybrid = HybridRetriever.from_chroma_store(store)

        self.assertEqual(hybrid.count, 3)
        results = hybrid.retrieve("waterfall", k=3)
        self.assertEqual(results[0]["source"], "report.md")

    def test_existing_bm25_index_reused(self):
        """显式传入的 BM25 索引被复用(不重复构建)"""
        hybrid = HybridRetriever(self.collection, bm25_index=self.index)
        self.assertIs(hybrid._bm25, self.index)


if __name__ == "__main__":
    unittest.main()
