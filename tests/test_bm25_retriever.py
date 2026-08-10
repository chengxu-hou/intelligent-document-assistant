# BM25 检索器单元测试 — 完全离线, 无需 API / 无需向量库
import unittest

from app.rag.bm25_retriever import BM25Retriever, tokenize


class TestTokenize(unittest.TestCase):
    """分词器测试"""

    def test_english_words_lowercased(self):
        self.assertEqual(tokenize("Waterfall Model"), ["waterfall", "model"])

    def test_numbers_kept(self):
        self.assertEqual(tokenize("version 2.5"), ["version", "2", "5"])

    def test_cjk_single_chars(self):
        # 中文按单字切分
        self.assertEqual(tokenize("算法"), ["算", "法"])

    def test_mixed_language(self):
        # 中英混合
        tokens = tokenize("BM25算法")
        self.assertEqual(tokens, ["bm25", "算", "法"])

    def test_empty_text(self):
        self.assertEqual(tokenize(""), [])


class TestBM25Retriever(unittest.TestCase):
    """BM25 核心检索测试"""

    def setUp(self):
        # 英文语料: 3 篇主题不同的文档
        self.english_corpus = [
            "The waterfall model is a sequential software development process.",
            "Agile development emphasizes iterative delivery and customer feedback.",
            "Testing ensures software quality through automated test suites.",
        ]
        self.retriever = BM25Retriever(self.english_corpus)

    def test_english_retrieval_hits_relevant_doc(self):
        """query 词项命中的文档应排在最前"""
        results = self.retriever.retrieve("waterfall model", k=3)

        self.assertEqual(len(results), 1)  # 只有 doc0 同时含 waterfall 和 model
        self.assertEqual(results[0]["index"], 0)
        self.assertGreater(results[0]["score"], 0)

    def test_multiple_hits_ordered_by_score(self):
        """"software" 出现在 doc0 和 doc2, 应两者都返回"""
        results = self.retriever.retrieve("software", k=3)

        self.assertEqual(len(results), 2)
        # 结果按得分降序
        scores = [r["score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_rare_term_gets_higher_idf(self):
        """稀有词应比常见词得分更高(相同 tf 条件下)"""
        # "waterfall" 只出现在 doc0 (稀有); "development" 出现在 doc0+doc1 (常见)
        rare = self.retriever.retrieve("waterfall", k=1)[0]
        common = self.retriever.retrieve("development", k=1)[0]
        self.assertGreater(rare["score"], common["score"])

    def test_no_match_returns_empty(self):
        """无任何词项命中的 query 返回空列表"""
        results = self.retriever.retrieve("quantum physics", k=3)
        self.assertEqual(results, [])

    def test_cjk_retrieval(self):
        """中文单字检索"""
        corpus = [
            "本项目使用机器学习算法进行数据处理。",
            "This project focuses on web development.",
        ]
        retriever = BM25Retriever(corpus)

        results = retriever.retrieve("算法", k=3)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["index"], 0)

    def test_short_doc_preferred_over_long(self):
        """长度归一化: 相同词频下, 短文档得分更高 (b=0.75 生效)"""
        # doc0 短 (词项 "apple" 出现 2 次), doc1 长 (词项 "apple" 出现 2 次 + 大量填充)
        corpus = [
            "apple apple",
            "apple apple " + "filler word " * 50,
        ]
        retriever = BM25Retriever(corpus)

        results = retriever.retrieve("apple", k=2)
        # 短文档应排第一
        self.assertEqual(results[0]["index"], 0)

    def test_empty_corpus_no_crash(self):
        """空语料不应崩溃, 返回空列表"""
        retriever = BM25Retriever([])
        self.assertEqual(retriever.retrieve("anything", k=3), [])

    def test_result_shape(self):
        """结果包含 index 和 score 字段"""
        results = self.retriever.retrieve("testing", k=1)
        self.assertEqual(
            set(results[0].keys()),
            {"index", "score"},
        )


if __name__ == "__main__":
    unittest.main()
