# BM25 词法检索(稀疏检索)核心实现
"""
BM25 (Best Matching 25) — 经典的词法/稀疏检索算法。

与向量检索(dense)的互补关系:
  - 向量检索: 语义匹配, 能理解"汽车"≈"轿车", 但对专有名词/精确术语弱
  - BM25:     词法匹配, 精确命中术语/编号, 但不理解同义词

评分公式:
  score(q, d) = Σ_i  IDF(q_i) * [tf(q_i, d) * (k1 + 1)] / [tf(q_i, d) + k1 * (1 - b + b * |d| / avgdl)]

  - tf(q_i, d): 词项 q_i 在文档 d 中的词频
  - |d|:         文档长度(词数), avgdl: 语料平均文档长度
  - IDF(q_i):    逆文档频率 = ln(1 + (N - df + 0.5) / (df + 0.5))   (Robertson 平滑)
                 出现文档越多的词, 区分度越低, 权重越小

超参数(Elasticsearch 默认值):
  - k1 = 1.2: 词频饱和控制。tf 再大, 得分不会无限增长(上限 ~k1+1)
  - b  = 0.75: 文档长度归一化强度。0 = 忽略长度, 1 = 完全按长度惩罚

设计决策:
  - 手写实现而非引入 rank_bm25 库 —— 学习项目以讲清公式为目标
  - 分词器零依赖: 英文按单词(小写), 中文按单字
    (生产方案是 jieba 分词; 单字切分对 BM25 可用但粒度粗)
  - 只依赖标准库, 离线可测
"""

import math
import re
from typing import Dict, List, Tuple

# 默认超参数 —— 与 Elasticsearch 一致
DEFAULT_K1 = 1.2
DEFAULT_B = 0.75


def tokenize(text: str) -> List[str]:
    """中英文混合分词器(零依赖)。

    英文/数字: 按单词切分并小写, 如 "Waterfall Model" -> ["waterfall", "model"]
    中文:      按单字切分, 如 "算法" -> ["算", "法"]
    """
    tokens: List[str] = []

    # 英文单词和数字: 连续字母/数字串, 统一小写
    tokens.extend(re.findall(r"[a-z0-9]+", text.lower()))

    # 中文单字: 匹配每个 CJK 统一表意文字
    tokens.extend(re.findall(r"[一-鿿]", text))

    return tokens


class BM25Retriever:
    """BM25 检索器。

    使用方式:
        retriever = BM25Retriever(corpus)          # corpus: List[str] 文档列表
        results = retriever.retrieve(query, k=3)   # 返回按分数降序的结果

    构建索引时(O(n·m) 预处理)一次性统计:
        - 每篇文档的词频表  tf[d][term]  → 检索时 O(1) 取词频
        - 每个词的出现文档数 df[term]   → 计算 IDF
        - 文档长度与平均长度          → 长度归一化
    检索时只需遍历一次语料, 计算每个 query 词项对每篇文档的贡献。
    """

    def __init__(self, corpus: List[str], k1: float = DEFAULT_K1, b: float = DEFAULT_B):
        """构建 BM25 索引。

        参数:
            corpus: 文档列表(纯文本)。调用方负责把 Document 转成 str
            k1, b: BM25 超参数, 默认 Elasticsearch 取值
        """
        self.k1 = k1
        self.b = b
        self._build_index(corpus)

    # ---------- 索引构建 ----------

    def _build_index(self, corpus: List[str]) -> None:
        """预处理语料: 统计词频、文档频率、文档长度。

        数据结构:
            _doc_tfs:   [{term: tf}, ...] 每篇文档的词频表
            _doc_len:   [len1, len2, ...] 每篇文档的 token 数
            _df:        {term: df} 每个词出现在多少篇文档中
            _avgdl:     平均文档长度
        """
        self._doc_tfs: List[Dict[str, int]] = []
        self._doc_len: List[int] = []
        self._df: Dict[str, int] = {}
        self._total_docs = len(corpus)

        for text in corpus:
            tokens = tokenize(text)

            # 词频表: {词: 出现次数}
            tf: Dict[str, int] = {}
            for term in tokens:
                tf[term] = tf.get(term, 0) + 1

            self._doc_tfs.append(tf)
            self._doc_len.append(len(tokens))

            # 文档频率: 该词出现过的文档集合(用 set 去重)
            for term in set(tokens):
                self._df[term] = self._df.get(term, 0) + 1

        # 平均文档长度(除零保护: 空语料时取 1)
        self._avgdl = sum(self._doc_len) / len(self._doc_len) if self._doc_len else 1.0

    # ---------- 评分 ----------

    def _idf(self, term: str) -> float:
        """逆文档频率 (Robertson-Sparck Jones 平滑)。

        idf = ln(1 + (N - df + 0.5) / (df + 0.5))
        - 加 0.5 平滑避免 df=N 时出现负数/除零
        - ln(1 + ...) 保证极端情况(df → N)时 idf 仍 > 0
        """
        df = self._df.get(term, 0)
        return math.log(1 + (self._total_docs - df + 0.5) / (df + 0.5))

    def _score_doc(self, query_terms: List[str], doc_idx: int) -> float:
        """计算单篇文档对 query 的 BM25 得分。

        公式核心:
          term_score = idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl / avgdl))

        直觉:
        - 词频 tf 越大得分越高, 但 k1 使增益递减(词频饱和)
        - 文档越长(相对平均), 分母越大, 得分被惩罚 —— 同一词出现 N 次
          在短文档里更有意义
        """
        tf_dict = self._doc_tfs[doc_idx]
        doc_len = self._doc_len[doc_idx]

        score = 0.0
        for term in query_terms:
            tf = tf_dict.get(term, 0)
            if tf == 0:
                continue  # 词项未出现在该文档中, 贡献为 0

            # 长度归一化因子: 1 - b + b * (dl / avgdl)
            length_norm = 1 - self.b + self.b * (doc_len / self._avgdl)

            # 词项得分 = IDF × 词频饱和项
            term_score = self._idf(term) * (tf * (self.k1 + 1)) / (tf + self.k1 * length_norm)
            score += term_score

        return score

    # ---------- 检索 ----------

    def retrieve(self, query: str, k: int = 3) -> List[Dict]:
        """检索与 query 最相关的 k 篇文档。

        返回按得分降序的结果列表, 每项:
            {
                "index": 文档在语料中的下标(用于回溯原文),
                "score": BM25 得分,
            }

        设计决策: 得分为 0(无任何词项命中)的结果直接丢弃,
        避免给 LLM/上层返回一堆不相关文档。
        """
        query_terms = tokenize(query)
        if not query_terms:
            return []

        # 对每篇文档打分, 保留正分结果
        scored: List[Tuple[float, int]] = []
        for doc_idx in range(self._total_docs):
            score = self._score_doc(query_terms, doc_idx)
            if score > 0:
                scored.append((score, doc_idx))

        # 按得分降序, 取前 k 个
        scored.sort(key=lambda x: x[0], reverse=True)

        return [
            {"index": idx, "score": round(score, 4)}
            for score, idx in scored[:k]
        ]


if __name__ == "__main__":
    # 手动验证: 中英文混合语料
    corpus = [
        "The waterfall model is a sequential software development process.",
        "Agile development emphasizes iterative delivery and feedback.",
        "本项目使用 BM25 算法进行关键词检索, 算法是检索系统的核心。",
    ]

    retriever = BM25Retriever(corpus)

    for query in ["waterfall development", "算法"]:
        print(f"\n查询: {query!r}")
        for r in retriever.retrieve(query, k=3):
            print(f"  index={r['index']}  score={r['score']}")
            print(f"  doc: {corpus[r['index']][:60]}...")
