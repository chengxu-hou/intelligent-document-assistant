# RRF 融合策略 — Reciprocal Rank Fusion (Milestone 3, Commit 4/7)
"""
rrf_fusion — 只按排名不看分数的融合策略, 作为可插拔 fusion 接入 HybridRetriever。

公式(来自 Cormack et al. 2009, 与 Elasticsearch / Weaviate 等生产实现一致):
    score(d) = Σ_{r ∈ 检索器给出的排名}  1 / (constant + r)

为什么用 RRF 而不是加权归一化:
  - 加权归一化(weighted_fusion)必须先统一量纲: 稠密相似度 ∈ [0,1],
    BM25 得分无上界(常见 0~10+), 需要按当次最大值归一化, 归一化本身引入
    对"当次结果分布"的依赖 —— 单条高分结果会压低其他所有结果
  - RRF 只看排名: 不管两侧得分是 0~1、0~10 还是 0~100, 只关心
    "每个 chunk 排第几"。第 1 名永远是 1/(60+1), 与原始分数量纲完全无关,
    天然免疫不同检索器之间的尺度差异 —— 这也是面试常问
    "为什么融合要用 RRF?" 的核心答案

设计决策:
  - 纯函数 + 与 weighted_fusion 相同的签名 (dense_results, sparse_results, k):
    直接可作 HybridRetriever 的 fusion 参数传入, 无需任何包装
  - constant 默认 60(论文与生产系统标准值), 可传参调整 —— 若不想用默认值,
    包一层闭包即可: lambda d, s, k: rrf_fusion(d, s, k, constant=30)
  - 去重累加: 同一 chunk 两侧都命中时, 两侧贡献相加 —— 与 weighted_fusion
    的"贡献相加"语义一致(踩坑记录: 不能取较大者, 会短路掉另一半贡献)
  - 单侧容错: 一侧无结果时直接返回另一侧(截断到 k), 不重打分 ——
    此时排名即原排序, RRF 等价于原样返回, 保持项目"优雅降级"惯例
  - 结果格式与 HybridRetriever 对齐: {content, source, page?, score},
    去重时保留先出现一侧的 source/page 元数据

使用方式:
    from app.rag.hybrid_retriever import HybridRetriever
    from app.rag.rrf import rrf_fusion

    hybrid = HybridRetriever(collection, fusion=rrf_fusion)   # 直接传入
    results = hybrid.retrieve("用户问题", k=3)
"""

from typing import Dict, List


def rrf_fusion(
    dense_results: List[Dict],
    sparse_results: List[Dict],
    k: int,
    constant: int = 60,
) -> List[Dict]:
    """Reciprocal Rank Fusion: 按排名倒数融合两侧结果。

    输入两侧结果必须各自按相关度降序, 每项含 content/source/score
    (score 在此策略中被忽略 —— 只看排名, 这就是 RRF 免疫量纲的机制)。

    流程:
      1. 单侧为空 → 直接返回另一侧(截断到 k)
      2. 同一 chunk 两侧都可能命中 → 按 content 去重,
         score = 1/(constant + 稠密侧排名) + 1/(constant + 稀疏侧排名)
      3. 按融合得分降序, 截断到 k

    参数:
        k:        返回结果数
        constant: 平滑常数(默认 60, 与 Elasticsearch 一致)

    返回:
        [{content, source, page?, score}, ...]; 两侧全空返回 []
    """
    # 单侧无结果: 优雅降级(排名即原序, RRF 打出来的分与原序完全一致,
    # 直接返回另一侧等价且更省事)
    if not dense_results:
        return sparse_results[:k]
    if not sparse_results:
        return dense_results[:k]

    # content -> result 映射, 按 content 去重(同一 chunk 两侧都可能命中)
    merged: Dict[str, Dict] = {}

    def add_side(results: List[Dict]) -> None:
        """把一侧的 RRF 贡献累加进映射。

        RRF 只看排名: 每侧第 i 个结果的贡献固定为 1/(constant + i + 1),
        与它的原始 score 完全无关 —— 分数悬殊的两侧也能直接相加。
        """
        for rank, result in enumerate(results):
            contribution = 1 / (constant + rank + 1)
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
            # 两侧都命中时贡献相加(不能用"取较大者")
            item["score"] += contribution

    add_side(dense_results)
    add_side(sparse_results)

    # 按融合得分降序, 截断到 k
    results = sorted(merged.values(), key=lambda x: x["score"], reverse=True)
    return results[:k]


if __name__ == "__main__":
    # 手动验证: 构造两侧结果, 演示 RRF 只看排名、免疫量纲差异
    dense = [
        {"content": "doc A", "source": "a.md", "score": 1.0},
        {"content": "doc B", "source": "a.md", "score": 0.9},
        {"content": "doc C", "source": "a.md", "score": 0.8},
    ]
    # 稀疏侧得分高达 10+, 但 RRF 不看它 —— 排序只由排名决定
    sparse = [
        {"content": "doc B", "source": "a.md", "score": 12.3},
        {"content": "doc D", "source": "a.md", "score": 11.1},
        {"content": "doc E", "source": "a.md", "score": 10.9},
    ]

    print("=== RRF 融合(constant=60) ===")
    for r in rrf_fusion(dense, sparse, k=3):
        print(f"  score={r['score']:.6f}  content={r['content']}")
    print("  doc A: 1/61         = 0.016393")  # 仅稠密侧第 1 名
    print("  doc B: 1/61 + 1/62  = 0.032516")  # 两侧都命中, 贡献相加
