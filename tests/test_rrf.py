# RRF 融合单元测试 — 完全离线, 精确断言公式得分
import unittest

from app.rag.bm25_index import BM25IndexBuilder
from app.rag.hybrid_retriever import HybridRetriever
from app.rag.rrf import rrf_fusion


def _result(content, score, source="a.md", page=None):
    """构造单条结果, page 可选(与 DocSearchTool 格式一致)。"""
    r = {"content": content, "source": source, "score": score}
    if page is not None:
        r["page"] = page
    return r


class TestRRFusion(unittest.TestCase):
    """RRF 融合测试。

    核心断言点: RRF 只看排名不看分数 ——
    同一组排名, 无论原始得分是 0~1 还是 0~100, 融合结果完全相同。
    """

    def test_formula_rank_contributions(self):
        """公式精确断言: 第 r 名的贡献 = 1/(60 + r)

        注意: 另一侧必须非空且不重叠 —— 若传 [] 会触发"优雅降级直接返回
        另一侧"路径, 不走公式(那是有意设计的容错行为, 见单侧容错测试)。
        """
        dense = [_result(f"doc{i}", 1.0 - i / 10) for i in range(3)]
        sparse = [_result("other", 9.9)]    # 不重叠, 只让稠密侧走公式

        # k=4 防止截断掉 doc2(并列时的截断顺序不稳定, 按 content 断言不受影响)
        results = rrf_fusion(dense, sparse, k=4)

        # 按 content 断言(稀疏侧 "other" 第 1 名贡献 1/61, 与 doc0 并列,
        # 并列时的先后顺序不稳定, 不依赖位置)
        by_content = {r["content"]: r["score"] for r in results}
        self.assertEqual(by_content["doc0"], 1 / 61)    # 稠密第 1 名
        self.assertEqual(by_content["doc1"], 1 / 62)    # 第 2 名
        self.assertEqual(by_content["doc2"], 1 / 63)    # 第 3 名
        self.assertEqual(by_content["other"], 1 / 61)   # 稀疏第 1 名

    def test_rank_only_immune_to_score_scale(self):
        """免疫量纲: 原始得分差距 1000 倍, 融合结果完全不变(只看排名)"""
        dense = [
            _result("doc A", 1.0),
            _result("doc B", 0.9),
            _result("doc C", 0.8),
        ]
        sparse = [
            _result("doc B", 12.3),     # BM25 得分无上界
            _result("doc D", 11.1),
            _result("doc E", 10.9),
        ]

        normal = rrf_fusion(dense, sparse, k=3)

        # 换一组分数尺度完全不同的输入(排名不变), 结果必须逐项相等
        dense_2 = [
            _result("doc A", 0.01),
            _result("doc B", 0.009),
            _result("doc C", 0.008),
        ]
        sparse_2 = [
            _result("doc B", 123.0),
            _result("doc D", 111.0),
            _result("doc E", 109.0),
        ]
        rescaled = rrf_fusion(dense_2, sparse_2, k=3)

        for r1, r2 in zip(normal, rescaled):
            self.assertEqual(r1["content"], r2["content"])
            self.assertAlmostEqual(r1["score"], r2["score"])

    def test_both_sides_hit_accumulates(self):
        """同一 chunk 两侧都命中: 贡献相加(1/61 + 1/62)"""
        dense = [_result("doc B", 1.0), _result("doc A", 0.5)]
        sparse = [_result("doc B", 9.9), _result("doc C", 8.8)]

        results = rrf_fusion(dense, sparse, k=3)

        # doc B 稠密第 1(1/61) + 稀疏第 1(1/61) = 2/61
        by_content = {r["content"]: r["score"] for r in results}
        self.assertAlmostEqual(by_content["doc B"], 2 / 61)
        self.assertEqual(by_content["doc A"], 1 / 62)   # 仅稠密第 2
        self.assertEqual(by_content["doc C"], 1 / 62)   # 仅稀疏第 2

    def test_both_sides_hit_deduped_once(self):
        """两侧同时命中只出现一次(按 content 去重)"""
        dense = [_result("doc A", 1.0), _result("doc B", 0.5)]
        sparse = [_result("doc B", 9.9), _result("doc A", 8.8)]

        results = rrf_fusion(dense, sparse, k=3)

        self.assertEqual(len(results), 2)
        # doc A = 1/61(稠密) + 1/62(稀疏), doc B 反之 —— 两者相等
        self.assertAlmostEqual(results[0]["score"], 1 / 61 + 1 / 62)
        self.assertAlmostEqual(results[1]["score"], 1 / 61 + 1 / 62)

    def test_sparse_empty_returns_dense(self):
        """稀疏侧为空: 直接返回稠密侧(得分保留原语义, 不重打分)"""
        dense = [_result("doc A", 0.95), _result("doc B", 0.5)]

        results = rrf_fusion(dense, [], k=2)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["score"], 0.95)     # 原稠密相似度
        self.assertEqual(results[1]["score"], 0.5)

    def test_dense_empty_returns_sparse(self):
        """稠密侧为空(空库): 返回稀疏侧 BM25 结果"""
        sparse = [_result("doc X", 7.7)]

        results = rrf_fusion([], sparse, k=3)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["content"], "doc X")
        self.assertEqual(results[0]["score"], 7.7)

    def test_both_empty_returns_empty(self):
        """两侧全空返回 []"""
        self.assertEqual(rrf_fusion([], [], k=3), [])

    def test_truncates_to_k(self):
        """截断到 k"""
        dense = [_result(f"doc{i}", 1.0) for i in range(5)]
        results = rrf_fusion(dense, [], k=2)
        self.assertEqual(len(results), 2)

    def test_constant_parameter(self):
        """constant 可调: 更小常数放大靠前排名的差距"""
        dense = [_result("doc A", 1.0), _result("doc B", 0.9)]
        sparse = [_result("other", 9.9)]    # 不重叠, 保证走公式路径

        results = rrf_fusion(dense, sparse, k=3, constant=10)

        by_content = {r["content"]: r["score"] for r in results}
        self.assertEqual(by_content["doc A"], 1 / 11)   # 1/(10+1)
        self.assertEqual(by_content["doc B"], 1 / 12)

    def test_page_metadata_preserved(self):
        """page 元数据随结果保留(与 DocSearchTool 格式对齐)"""
        dense = [_result("doc A", 1.0, source="report.md", page="3")]

        results = rrf_fusion(dense, [], k=1)

        self.assertEqual(results[0]["source"], "report.md")
        self.assertEqual(results[0]["page"], "3")

    def test_pluggable_into_hybrid_retriever(self):
        """端到端: 作为 fusion 参数接入 HybridRetriever, 零改动现有代码"""
        documents = [
            "The waterfall model is a sequential development process.",
            "Agile development emphasizes iterative delivery and feedback.",
            "本项目使用 BM25 算法进行关键词检索。",
        ]
        metadatas = [
            {"source": "report.md", "page": 1},
            {"source": "report.md", "page": 2},
            {"source": "中文文档.md"},
        ]

        class FakeCollection:
            def __init__(self):
                self._documents = documents
                self._metadatas = metadatas

            def get(self, include=None):
                return {"documents": self._documents,
                        "metadatas": self._metadatas}

            def query(self, query_texts=None, n_results=None, include=None):
                n = min(n_results or 3, 3)
                return {
                    "documents": [self._documents[:n]],
                    "metadatas": [self._metadatas[:n]],
                    "distances": [[float(i) for i in range(n)]],
                }

        hybrid = HybridRetriever(FakeCollection(), fusion=rrf_fusion)

        # "waterfall" 稀疏侧只命中第 0 块, 稠密侧按 [0,1,2] 排名
        results = hybrid.retrieve("waterfall", k=3)
        self.assertEqual(results[0]["content"], documents[0])
        # doc0 = 1/61(稠密第1) + 1/61(稀疏第1) = 2/61
        self.assertAlmostEqual(results[0]["score"], 2 / 61)
        self.assertEqual(results[0]["page"], "1")
        # 融合得分 ∈ (0, 1], RRF 天然在单位区间
        for r in results:
            self.assertGreater(r["score"], 0.0)
            self.assertLessEqual(r["score"], 1.0)


if __name__ == "__main__":
    unittest.main()
