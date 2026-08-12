# BM25 索引构建单元测试 — 完全离线, 无需 API / 无需真实向量库
import unittest

from app.rag.bm25_index import BM25IndexBuilder


class FakeCollection:
    """模拟 Chroma Collection 的 get() 接口(与 bm25_index 约定的契约)。"""

    def __init__(self, documents=None, metadatas=None):
        self._documents = documents or []
        self._metadatas = metadatas or []

    def get(self, include=None):
        return {
            "documents": self._documents,
            "metadatas": self._metadatas,
        }


class TestBM25IndexBuilder(unittest.TestCase):
    """BM25 索引构建测试"""

    def setUp(self):
        self.collection = FakeCollection(
            documents=[
                "The waterfall model is a sequential development process.",
                "Agile development emphasizes iterative delivery and feedback.",
                "本项目使用 BM25 算法进行关键词检索。",
            ],
            metadatas=[
                {"source": "report.md", "page": 1},
                {"source": "report.md", "page": 2},
                {"source": "中文文档.md"},
            ],
        )
        self.index = BM25IndexBuilder(self.collection)

    def test_count_matches_chunks(self):
        """索引块数等于 collection 中的 chunk 数"""
        self.assertEqual(self.index.count, 3)

    def test_retrieve_returns_content_source_score(self):
        """结果包含 content/source/score 字段"""
        results = self.index.retrieve("waterfall model", k=3)

        self.assertEqual(len(results), 1)
        r = results[0]
        # 必需字段为 content/source/score; page 是可选字段
        self.assertTrue({"content", "source", "score"}.issubset(set(r.keys())))
        self.assertIn("waterfall", r["content"])
        self.assertEqual(r["source"], "report.md")
        self.assertGreater(r["score"], 0)

    def test_page_metadata_attached_as_str(self):
        """有 page 元数据的 chunk 附带 page 字段(字符串)"""
        results = self.index.retrieve("waterfall", k=3)
        self.assertEqual(results[0]["page"], "1")

    def test_no_page_metadata_omits_page(self):
        """无 page 元数据时不带 page 字段"""
        results = self.index.retrieve("BM25", k=3)
        self.assertNotIn("page", results[0])

    def test_source_defaults_to_unknown(self):
        """缺 source 元数据时兜底为 "unknown" """
        # 第三条 chunk 只有 source, 构造一条无任何元数据的索引
        index = BM25IndexBuilder(FakeCollection(
            documents=["A lone chunk about testing."],
            metadatas=[None],
        ))
        results = index.retrieve("testing", k=3)
        self.assertEqual(results[0]["source"], "unknown")

    def test_empty_collection_no_crash(self):
        """空 collection 构建空索引, 检索返回 [] 不崩溃"""
        index = BM25IndexBuilder(FakeCollection())
        self.assertEqual(index.count, 0)
        self.assertEqual(index.retrieve("anything", k=3), [])

    def test_results_sorted_by_score_desc(self):
        """结果按 score 降序"""
        index = BM25IndexBuilder(FakeCollection(
            documents=[
                "apple apple apple",            # 词频 3, 分高
                "apple",                        # 词频 1, 分低
            ],
            metadatas=[{"source": "a.md"}, {"source": "b.md"}],
        ))
        results = index.retrieve("apple", k=3)

        self.assertEqual(len(results), 2)
        scores = [r["score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(results[0]["content"], "apple apple apple")

    def test_from_chroma_store_with_mock_store(self):
        """from_chroma_store 接受带 _collection 的 store(mock 验证懒加载路径)"""
        class MockChroma:
            def __init__(self, collection):
                self._collection = collection

        store = MockChroma(self.collection)
        index = BM25IndexBuilder.from_chroma_store(store)

        self.assertEqual(index.count, 3)
        results = index.retrieve("waterfall", k=3)
        self.assertEqual(results[0]["source"], "report.md")


if __name__ == "__main__":
    unittest.main()
