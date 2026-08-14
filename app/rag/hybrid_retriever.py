# Hybrid 检索器 — 稠密(向量) + 稀疏(BM25) 融合检索 (Milestone 3, Commit 3/7)
"""
HybridRetriever — 同时运行向量检索与 BM25 检索, 并将两侧结果融合排序。

为什么需要混合检索:
  - 向量检索(dense): 语义匹配, 能理解"汽车"≈"轿车", 但对精确术语/编号/专有名词弱
  - BM25(sparse):    词法匹配, 精确命中"GPT-4o"、"RRF"等术语, 但不理解同义词
  - 两者互补: 融合后同一查询既能命中"换了个说法"的语义表达, 也能命中"术语原样出现"的段落

默认融合策略 —— 加权归一化(weighted_fusion):
  1. 稠密侧: 距离转相似度  sim = 1 / (1 + distance)   ∈ (0, 1]
  2. 稀疏侧: BM25 得分按当次结果最大值归一化          ∈ [0, 1]
  3. 最终分: fused = dense_weight * sim + sparse_weight * norm

  为什么必须先归一化: 稠密相似度 ∈ [0,1], 而 BM25 得分无上界(常见 0~10+),
  量纲不同直接相加, BM25 会淹没向量信号 —— 这正是 commit 4/7 引入 RRF 的原因:
  RRF 只看排名不看原始分数, 天然免疫不同检索器之间的量纲差异。

设计决策:
  - fusion 可插拔: 构造时传入自定义融合函数即可替换默认策略
    (Open/Closed —— 后续 RRF 作为新策略接入, 无需改动本模块)
  - 依赖注入 + 鸭子类型: 与 BM25IndexBuilder 一致, 接受 collection-like 对象
    (需暴露 Chroma Collection 的 get() 与 query() 接口), 测试注入 Fake 即可
  - 结果格式与 DocSearchTool / BM25IndexBuilder 对齐: {content, source, page?, score},
    score 为融合后的最终得分(归一化后量纲一致)
  - 容错: 稠密失败(空库抛异常)/ 稀疏无命中时, 返回另一侧结果; 全空返回 []

使用方式:
    from app.rag.hybrid_retriever import HybridRetriever

    # 方式一: 已有 langchain Chroma 实例(推荐)
    hybrid = HybridRetriever.from_chroma_store(chroma_store)

    # 方式二: 复用已构建的 BM25 索引 + 同一 collection
    hybrid = HybridRetriever(collection, bm25_index=index)

    results = hybrid.retrieve("用户问题", k=3)
    # -> [{"content": ..., "source": ..., "page": ..., "score": ...}, ...]
"""

from typing import Any, Callable, Dict, List, Optional

from app.rag.bm25_index import BM25IndexBuilder


def weighted_fusion(
    dense_results: List[Dict],
    sparse_results: List[Dict],
    k: int,
    dense_weight: float = 0.5,
    sparse_weight: float = 0.5,
) -> List[Dict]:
    """加权归一化融合(默认策略)。

    输入两侧结果必须各自按相关度降序, 且每项含 content/source/score
    (稠密侧 score 是相似度, 稀疏侧 score 是 BM25 原始得分)。

    流程:
      1. 单侧为空 → 直接返回另一侧(得分保留原语义, 截断到 k)
      2. 稀疏侧按当次最大值归一化到 [0, 1](与稠密相似度同量纲)
      3. 同一 chunk 可能两侧同时命中 → 按 content 去重, 两侧贡献相加
         (fused = dense_weight*sim + sparse_weight*norm, 缺一侧则该侧为 0)
      4. 按融合得分降序, 截断到 k

    参数:
        dense_weight, sparse_weight: 两侧权重, 默认各 0.5
    """
    # 单侧无结果: 优雅降级, 返回另一侧(不重新打分)
    if not dense_results:
        return sparse_results[:k]
    if not sparse_results:
        return dense_results[:k]

    # 稀疏侧最大值归一化(除零保护: 全 0 得分时按 1 处理)
    max_sparse = max(r["score"] for r in sparse_results) or 1.0

    # content -> result 映射, 用于去重(同一 chunk 两侧都可能命中)
    merged: Dict[str, Dict] = {}

    def add(result: Dict, norm_score: float, weight: float) -> None:
        """累加一侧的加权贡献: 两侧都命中时, fused = 两侧贡献之和。

        不能用"取较大者" —— 0.5*1.0(稠密) + 0.5*1.0(稀疏) 应等于 1.0,
        而不是两者中的 0.5。
        """
        contribution = weight * norm_score
        item = merged.get(result["content"])
        if item is None:
            item = {
                "content": result["content"],
                "source": result["source"],
                "score": 0.0,
            }
            if "page" in result:
                item["page"] = result["page"]
            merged[result["content"]] = item
        item["score"] += contribution

    # 稠密侧 score 已是相似度, 直接用; 稀疏侧先归一化再加权
    for r in dense_results:
        add(r, r["score"], dense_weight)
    for r in sparse_results:
        add(r, r["score"] / max_sparse, sparse_weight)

    # 按融合得分降序, 截断到 k
    results = sorted(merged.values(), key=lambda x: x["score"], reverse=True)
    return results[:k]


class HybridRetriever:
    """稠密(向量) + 稀疏(BM25) 混合检索器。"""

    def __init__(
        self,
        collection: Any,
        bm25_index: Optional[BM25IndexBuilder] = None,
        dense_weight: float = 0.5,
        sparse_weight: float = 0.5,
        fusion: Optional[Callable[[List[Dict], List[Dict], int], List[Dict]]] = None,
    ):
        """参数:
            collection: Chroma Collection 兼容对象, 需暴露:
                - get(include=["documents", "metadatas"])   (BM25 索引构建用)
                - query(query_texts, n_results, include)    (稠密检索用)
            bm25_index: 已构建的 BM25IndexBuilder; 未传则现场构建一次
            dense_weight / sparse_weight: 默认融合策略的权重(0~1)
            fusion: 自定义融合函数 (dense_results, sparse_results, k) -> 结果列表;
                    默认使用 weighted_fusion(与权重参数配合)
        """
        self._collection = collection
        # 复用已有索引(推荐, 避免每次检索重建); 未传入则现场构建
        self._bm25 = bm25_index or BM25IndexBuilder(collection)

        # 默认融合: 闭包绑定权重, 保持 weighted_fusion 为纯函数
        if fusion is None:
            fusion = (
                lambda d, s, k: weighted_fusion(d, s, k, dense_weight, sparse_weight)
            )
        self._fusion = fusion

    @classmethod
    def from_chroma_store(cls, store: Any, **kwargs) -> "HybridRetriever":
        """便捷入口: 从 langchain_chroma.Chroma 实例构建。

        鸭子类型: 只需 store 暴露 _collection(Chroma 包装器内部持有的
        chromadb.Collection), 与 BM25IndexBuilder.from_chroma_store 对称。
        """
        if not hasattr(store, "_collection"):
            raise TypeError("store 必须暴露 _collection(Chroma 实例内部持有的 Collection)")
        collection = store._collection
        # 未显式传入 BM25 索引时, 现场从同一 collection 构建
        if "bm25_index" not in kwargs:
            kwargs["bm25_index"] = BM25IndexBuilder(collection)
        return cls(collection, **kwargs)

    @property
    def count(self) -> int:
        """语料块数(BM25 索引中的文档数)。"""
        return self._bm25.count

    def retrieve(self, query: str, k: int = 3) -> List[Dict]:
        """混合检索: 稠密 + 稀疏并行取结果, 再融合排序。

        参数:
            query: 用户问题/搜索关键词
            k:     返回结果数

        返回:
            [{content, source, page?, score}, ...] 按融合得分降序;
            score 为归一化后的融合得分(单侧降级时保留该侧原始得分);
            全空时返回 []。
        """
        dense_results = self._dense_retrieve(query, k)
        sparse_results = self._bm25.retrieve(query, k)
        return self._fusion(dense_results, sparse_results, k)

    # ---------- 稠密侧 ----------

    def _dense_retrieve(self, query: str, k: int) -> List[Dict]:
        """Chroma Collection 向量检索, 距离转相似度后输出统一格式。

        距离越近(越小)相似度越高: sim = 1 / (1 + distance) ∈ (0, 1]。
        """
        try:
            resp = self._collection.query(
                query_texts=[query],
                n_results=k,
                include=["documents", "metadatas", "distances"],
            )
        except Exception:
            # 空库/向量库未构建时 Chroma 会抛异常 —— 返回空列表不崩溃
            return []

        # query_texts 传了单元素列表, 各字段都是 List[List], 取第 0 组
        docs = (resp.get("documents") or [[]])[0]
        metas = (resp.get("metadatas") or [[]])[0]
        dists = (resp.get("distances") or [[]])[0]

        results: List[Dict] = []
        for content, meta, dist in zip(docs, metas, dists):
            meta = meta or {}
            result: Dict[str, Any] = {
                "content": content,
                "source": meta.get("source", "unknown"),
                "score": 1 / (1 + dist),
            }
            if "page" in meta:
                result["page"] = str(meta["page"])

            results.append(result)

        return results


if __name__ == "__main__":
    # 手动验证: FakeCollection 同时模拟 Chroma Collection 的 get()(稀疏侧)
    # 与 query()(稠密侧, 固定距离模拟相似度排序)
    class FakeCollection:
        def __init__(self, docs):
            self._docs = docs

        def get(self, include=None):
            return {
                "documents": [d["content"] for d in self._docs],
                "metadatas": [d.get("metadata", {}) for d in self._docs],
            }

        def query(self, query_texts=None, n_results=None, include=None):
            docs = [d["content"] for d in self._docs]
            n = min(n_results or len(docs), len(docs))
            return {
                "documents": [docs[:n]],
                "metadatas": [[d.get("metadata", {}) for d in self._docs[:n]]],
                # 距离 = 下标: 第 0 块与查询最相似
                "distances": [[float(i) for i in range(n)]],
            }

    fake = FakeCollection([
        {"content": "The waterfall model is a sequential development process.",
         "metadata": {"source": "test.md", "page": 1}},
        {"content": "Agile development emphasizes iterative delivery and feedback.",
         "metadata": {"source": "test.md", "page": 2}},
        {"content": "本项目使用 BM25 算法进行关键词检索。",
         "metadata": {"source": "中文文档.md"}},
    ])

    hybrid = HybridRetriever(fake)
    print(f"索引构建完成: 共 {hybrid.count} 块")

    for query in ["waterfall development", "算法", "xyz not found"]:
        print(f"\n查询: {query!r}")
        for r in hybrid.retrieve(query, k=3):
            print(f"  score={r['score']:.4f}  source={r['source']}  page={r.get('page', '-')}")
            print(f"  content: {r['content'][:40]}...")
