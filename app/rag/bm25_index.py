# BM25 索引构建 — 与 ChromaDB 向量库打通
"""
将 ChromaDB 中的全量 chunks 构建为 BM25 索引(词法检索), 并输出
与 DocSearchTool 一致的 {content, source, page} 结果格式, 额外附上 score
(score 预留给后续 RRF 融合排序使用)。

设计决策:
  - 桥接层而非修改 BM25Retriever 核心 —— Open/Closed 原则:
    核心只认 "List[str] 语料 + 下标", 元数据/来源信息由本层负责挂接
  - 依赖注入保证离线可测: 构造函数接受 collection-like 对象,
    只需暴露 Chroma Collection 的 get(include=[...]) 接口,
    测试注入 FakeCollection 即可, 无需真实向量库
  - from_chroma_store(): 接收 langchain Chroma 实例的便捷入口,
    langchain_chroma 懒加载导入 —— 模块在未安装该依赖时仍可导入
  - 空库容错: 空 collection 构建空索引, 检索返回 [], 不崩溃

使用方式:
    from app.rag.bm25_index import BM25IndexBuilder

    # 方式一: 已有 langchain Chroma 实例(推荐)
    index = BM25IndexBuilder.from_chroma_store(chroma_store)

    # 方式二: 任意 Chroma Collection 兼容对象
    index = BM25IndexBuilder(collection)

    results = index.retrieve("用户问题", k=3)
    # -> [{"content": ..., "source": ..., "page": ..., "score": ...}, ...]
"""

from typing import Any, Dict, List, Optional

from app.rag.bm25_retriever import BM25Retriever


class BM25IndexBuilder:
    """ChromaDB 全量 chunks → BM25 索引的桥接器。"""

    def __init__(self, collection: Any):
        """从 collection 读取全量文档块并构建 BM25 索引。

        参数:
            collection: Chroma Collection 兼容对象,
                要求提供 get(include=["documents", "metadatas"])
                返回 {"documents": List[str], "metadatas": List[dict]}
        """
        data = collection.get(include=["documents", "metadatas"])

        # Chroma 对无元数据的情况可能返回 None, 统一兜底为空列表
        self._texts: List[str] = data.get("documents") or []
        self._metadatas: List[Optional[Dict]] = data.get("metadatas") or []

        # 复用 BM25 核心: 语料就是全部 chunk 文本
        self._bm25 = BM25Retriever(self._texts)

    @classmethod
    def from_chroma_store(cls, store: Any) -> "BM25IndexBuilder":
        """便捷入口: 从 langchain_chroma.Chroma 实例构建。

        鸭子类型: 只需 store 暴露 _collection(Chroma 包装器内部持有的
        chromadb.Collection)。不强制 isinstance ——
          1. 便于测试注入 mock, 维持离线可测惯例
          2. 避免模块顶层依赖 langchain_chroma
        """
        if not hasattr(store, "_collection"):
            raise TypeError("store 必须暴露 _collection(Chroma 实例内部持有的 Collection)")
        return cls(store._collection)

    @property
    def count(self) -> int:
        """索引中的文档块数量(便于打印构建结果)。"""
        return len(self._texts)

    def retrieve(self, query: str, k: int = 3) -> List[Dict]:
        """BM25 词法检索, 返回与 DocSearchTool 兼容的结果。

        参数:
            query: 查询词/问题
            k:     返回结果数

        返回:
            [{content, source, page?, score}, ...] 按相关度降序;
            空索引或无命中时返回 []。
        """
        hits = self._bm25.retrieve(query, k=k)

        results: List[Dict] = []
        for hit in hits:
            idx = hit["index"]

            # 元数据可能缺失(某些 chunk 无 metadata), 兜底为空 dict
            meta = self._metadatas[idx] or {}

            result: Dict[str, Any] = {
                "content": self._texts[idx],
                "source": meta.get("source", "unknown"),
                "score": hit["score"],
            }
            # 页码不是每个文档都有, 有则附加(与 DocSearchTool 格式一致)
            if "page" in meta:
                result["page"] = str(meta["page"])

            results.append(result)

        return results


if __name__ == "__main__":
    # 手动验证: FakeCollection 模拟 Chroma Collection 接口
    class FakeCollection:
        def get(self, include):
            return {
                "documents": [
                    "The waterfall model is a sequential development process.",
                    "Agile development emphasizes iterative delivery.",
                    "本项目使用 BM25 算法进行关键词检索。",
                ],
                "metadatas": [
                    {"source": "test.md", "page": 1},
                    {"source": "test.md", "page": 2},
                    {"source": "中文文档.md"},
                ],
            }

    index = BM25IndexBuilder(FakeCollection())
    print(f"索引构建完成: 共 {index.count} 块")

    for query in ["waterfall development", "算法"]:
        print(f"\n查询: {query!r}")
        for r in index.retrieve(query, k=3):
            print(f"  score={r['score']}  source={r['source']}  page={r.get('page', '-')}")
            print(f"  content: {r['content'][:40]}...")
