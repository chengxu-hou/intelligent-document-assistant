# 混合检索适配层测试 — UI 链路接入混合检索 (Milestone 3, Commit 6/7)
# 完全离线: Fake 检索器 + 注入式版本/构建函数, 不触真实向量库与 API
import unittest
from unittest import mock

from langchain_core.documents import Document

from app.rag import hybrid_adapter
from app.rag.hybrid_adapter import (
    clear_cache,
    get_cached_hybrid_retriever,
    retrieve_documents,
    to_document,
    to_documents,
)
from app.rag.hybrid_retriever import HybridRetriever
from app.rag.rrf import rrf_fusion


class FakeHybrid:
    """模拟 HybridRetriever: 记录调用参数, 返回预置的 dict 结果。"""

    def __init__(self, results=None):
        self._results = results or []
        self.calls = []

    def retrieve(self, query, k=3):
        self.calls.append((query, k))
        return self._results


class TestToDocument(unittest.TestCase):
    """dict → Document 的形状映射(纯函数, 离线可测)。"""

    def test_maps_all_fields(self):
        """content/source/page/score 全部落到 page_content / metadata"""
        doc = to_document({
            "content": "RRF 只看排名不看分数",
            "source": "report.md",
            "page": "2",
            "score": 0.98,
        })

        self.assertIsInstance(doc, Document)
        self.assertEqual(doc.page_content, "RRF 只看排名不看分数")
        self.assertEqual(doc.metadata, {
            "source": "report.md",
            "page": "2",
            "score": 0.98,
        })

    def test_omits_page_when_absent(self):
        """无 page 时不带该键 —— 与 chat.py 的 metadata.get("page", "N/A") 兜底配合"""
        doc = to_document({"content": "内容", "source": "a.md", "score": 0.1})

        self.assertNotIn("page", doc.metadata)
        # chat.py 拼 sources 时的读取方式保持不变, 仍能取到兜底值
        self.assertEqual(doc.metadata.get("page", "N/A"), "N/A")

    def test_missing_source_falls_back(self):
        """source 缺失时兜底为 unknown(与 HybridRetriever 内部约定一致)"""
        doc = to_document({"content": "内容", "score": 0.1})

        self.assertEqual(doc.metadata["source"], "unknown")

    def test_batch_and_empty(self):
        """批量转换保持顺序; 空列表进, 空列表出"""
        docs = to_documents([
            {"content": "A", "source": "a.md", "score": 0.9},
            {"content": "B", "source": "b.md", "score": 0.5},
        ])

        self.assertEqual([d.page_content for d in docs], ["A", "B"])
        self.assertEqual(to_documents([]), [])


class TestRetrieveDocuments(unittest.TestCase):
    """retrieve_documents() —— 检索 + 适配, 检索器可注入。"""

    def test_injected_retriever_passthrough(self):
        """注入 Fake 时参数透传, 返回 Document 列表"""
        fake = FakeHybrid([
            {"content": "混合检索", "source": "report.md", "score": 0.7},
        ])

        docs = retrieve_documents("什么是 RRF?", k=5, retriever=fake)

        # 调用参数透传: query + k
        self.assertEqual(fake.calls, [("什么是 RRF?", 5)])

        # 返回 Document —— chat.py 靠 page_content 拼 context
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0].page_content, "混合检索")
        self.assertEqual(docs[0].metadata["source"], "report.md")

    def test_default_k_matches_doc_search(self):
        """默认 k=3 与 DocSearchTool.k 对齐(两条链路取值一致)"""
        fake = FakeHybrid([])

        retrieve_documents("q", retriever=fake)

        self.assertEqual(fake.calls, [("q", 3)])

    def test_empty_knowledge_base(self):
        """空库返回 [] 而不是抛异常(项目容错惯例, 与 DocSearchTool 一致)"""
        self.assertEqual(retrieve_documents("q", retriever=FakeHybrid([])), [])

    def test_uses_cached_retriever_by_default(self):
        """不传 retriever 时走带缓存的入口(接线断言, 防止缓存被绕过)"""
        fake = FakeHybrid([{"content": "x", "source": "s.md", "score": 1.0}])

        with mock.patch("app.rag.hybrid_adapter.get_cached_hybrid_retriever",
                        return_value=fake) as cached:
            docs = retrieve_documents("q")

        cached.assert_called_once()
        self.assertEqual([d.page_content for d in docs], ["x"])


class TestCachedHybridRetriever(unittest.TestCase):
    """get_cached_hybrid_retriever() —— 以语料块数为版本键的缓存。"""

    def setUp(self):
        # 模块级缓存跨用例共享, 每个用例前清空, 避免相互污染
        clear_cache()

    def tearDown(self):
        clear_cache()

    def test_builds_once_when_version_unchanged(self):
        """版本不变 → 只构建一次, 且复用同一实例(避免每问一句重建索引)"""
        builds = []

        def build():
            builds.append(1)
            return FakeHybrid()

        first = get_cached_hybrid_retriever(version_fn=lambda: 42, build_fn=build)
        second = get_cached_hybrid_retriever(version_fn=lambda: 42, build_fn=build)

        self.assertEqual(len(builds), 1)
        self.assertIs(first, second)

    def test_rebuilds_when_version_changes(self):
        """块数变化(追加文档/重建知识库) → 缓存失效并重建"""
        builds = []

        def build():
            retriever = FakeHybrid()
            builds.append(retriever)
            return retriever

        first = get_cached_hybrid_retriever(version_fn=lambda: 10, build_fn=build)
        same = get_cached_hybrid_retriever(version_fn=lambda: 10, build_fn=build)
        second = get_cached_hybrid_retriever(version_fn=lambda: 11, build_fn=build)

        self.assertEqual(len(builds), 2)
        self.assertIs(first, same)
        self.assertIsNot(first, second)

    def test_clear_cache_forces_rebuild(self):
        """clear_cache() 后即使版本不变也重建(手动强制刷新用)"""
        builds = []

        def build():
            builds.append(1)
            return FakeHybrid()

        get_cached_hybrid_retriever(version_fn=lambda: 1, build_fn=build)
        clear_cache()
        get_cached_hybrid_retriever(version_fn=lambda: 1, build_fn=build)

        self.assertEqual(len(builds), 2)

    def test_defaults_wire_to_real_helpers(self):
        """不传参时接的是真实实现(_corpus_version / _build_hybrid_retriever)"""
        with mock.patch.object(hybrid_adapter, "_corpus_version", return_value=7) as ver, \
             mock.patch.object(hybrid_adapter, "_build_hybrid_retriever") as build:
            build.return_value = FakeHybrid()

            get_cached_hybrid_retriever()

        ver.assert_called_once()
        build.assert_called_once()


class TestRealWiring(unittest.TestCase):
    """真实构建路径的接线测试(替换 Chroma 依赖, 不触真实向量库)。"""

    def setUp(self):
        clear_cache()

    def tearDown(self):
        clear_cache()

    def test_version_reads_count_and_builds_with_rrf(self):
        """版本号取自向量库块数; 构建出的检索器默认 RRF 融合, BM25 索引来自同一 collection"""
        class FakeCollection:
            def count(self):
                return 3

            def get(self, include=None):
                return {
                    "documents": ["a", "b", "c"],
                    "metadatas": [{}, {}, {}],
                }

        # Chroma 构造已收敛到 vector_store.get_vector_store(), 故补丁点随接线一起移动
        with mock.patch("app.rag.vector_store.Chroma") as chroma_cls, \
             mock.patch("app.rag.vector_store.get_embeddings"):
            chroma_cls.return_value._collection = FakeCollection()

            # 缓存键: 只读计数, 不构建索引
            self.assertEqual(hybrid_adapter._corpus_version(), 3)

            retriever = hybrid_adapter._build_hybrid_retriever()

        self.assertIsInstance(retriever, HybridRetriever)
        self.assertIs(retriever._fusion, rrf_fusion)
        # 稀疏索引已从同一 collection 构建(3 块)
        self.assertEqual(retriever.count, 3)


if __name__ == "__main__":
    unittest.main()
