# 检索逻辑
from langchain_chroma import Chroma

from app.rag.embedding import get_embeddings
from app.rag.hybrid_retriever import HybridRetriever
from app.rag.rrf import rrf_fusion

PERSIST_DIRECTORY = "data/vector_db"


def get_retriever():

    embeddings = get_embeddings()

    vector_store = Chroma(
        persist_directory=PERSIST_DIRECTORY,
        embedding_function=embeddings
    )

    return vector_store.as_retriever(
        search_kwargs={"k": 3}
    )


def get_hybrid_retriever():
    """构建混合检索器(向量 + BM25, RRF 融合) —— Milestone 3 集成入口。

    与 get_retriever()(纯向量)的区别:
      1. 稠密侧: 同一 Chroma store 做语义检索
      2. 稀疏侧: 从 store 的全量 chunks 构建 BM25 索引做词法检索
      3. 融合: 默认 RRF —— 只看排名, 免疫两侧得分量纲差异

    向后兼容: 新增函数, 不改动 get_retriever(), 现有调用方不受影响。
    """
    embeddings = get_embeddings()

    vector_store = Chroma(
        persist_directory=PERSIST_DIRECTORY,
        embedding_function=embeddings
    )

    # from_chroma_store 从 store 内部 collection 构建 BM25 索引,
    # fusion 传入 rrf_fusion —— 可插拔策略在集成入口落地
    return HybridRetriever.from_chroma_store(
        vector_store,
        fusion=rrf_fusion,
    )


if __name__ == "__main__":

    retriever = get_retriever()

    query = "What is Waterfall Model?"

    results = retriever.invoke(query)

    print(f"\n问题: {query}\n")

    for i, doc in enumerate(results, start=1):
        print(f"\n===== Result {i} =====")
        print(doc.page_content[:500])