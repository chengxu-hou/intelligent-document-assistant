# 混合检索适配层 — HybridRetriever(dict 输出) → LangChain Document (Milestone 3, Commit 6/7)
"""
为什么需要这一层(Adapter 模式):
  同一套混合检索有两个消费方, 但两者契约不同:
    - Agent 链路(DocSearchTool): 吃 {content, source, page?, score} 的 dict
      —— 便于序列化给 LLM, 也便于剥离内部字段(score)
    - UI 链路(app/llm/chat.py): 从纯向量检索继承下来的是 LangChain Document,
      下游靠 doc.page_content 拼 context、靠 doc.metadata 拼 sources 引用展示
  改写任一消费方的下游逻辑都会波及引用展示, 风险大; 而 HybridRetriever 内部
  已经做了一次 Document → dict(稠密侧结果转统一格式), 这里补上反向的
  dict → Document —— 两条链路各吃自己的形状, 转换成本集中在一处。

为什么在这里做缓存:
  HybridRetriever.from_chroma_store() 构造时会全量构建 BM25 索引, 成本 O(语料)。
  而 chat.py 每次提问都要取一次检索器(Streamlit 每次交互重跑整个脚本),
  不缓存 = 每问一句重建一次索引 —— 在"检索优化"的里程碑里反而引入延迟退化。
  缓存键 = 向量库当前块数: 追加文档/重建知识库后块数变化, 缓存自动失效。

  已知局限(不假装严密): 若"替换"文档后块数恰好不变, 缓存不会失效。
  本项目的知识库流程是追加式写入(build_vector_store 只 add 不 clear),
  块数单调增长, 因此该键在实践中有效; 严格做法是内容哈希或显式版本号。
  后果也有限: 命中的是"旧索引 → 检索结果不完整", 不会崩溃。

使用方式:
    from app.rag.hybrid_adapter import retrieve_documents

    docs = retrieve_documents("什么是 RRF?", k=3)   # -> List[Document]
"""

from typing import Any, Callable, Dict, List, Optional

from langchain_chroma import Chroma
from langchain_core.documents import Document

from app.rag.embedding import get_embeddings
from app.rag.hybrid_retriever import HybridRetriever
from app.rag.rrf import rrf_fusion

PERSIST_DIRECTORY = "data/vector_db"

# 模块级缓存: Streamlit 重跑脚本不会重新导入模块, 因此这里能跨交互存活。
# (若放在函数内局部变量, 每次提问都会重建索引, 缓存形同虚设)
_CACHED_RETRIEVER: Optional[HybridRetriever] = None
_CACHED_VERSION: Optional[int] = None


# ---------------------------------------------------------------- 形状适配
# 这两个是纯函数(无 IO、无副作用), 因此可以完全离线测试


def to_document(result: Dict[str, Any]) -> Document:
    """单条结果 dict → LangChain Document。

    字段映射:
        content -> page_content
        source  -> metadata["source"]
        page    -> metadata["page"]     (仅当存在 —— 配合 chat.py 的 .get("page", "N/A") 兜底)
        score   -> metadata["score"]    (融合得分; UI 暂不展示, 保留给调试与后续排序解释)

    注: page 在混合检索链路中是 str(见 BM25IndexBuilder), 而旧纯向量链路给的是 int。
    两者渲染结果一致(均用于 "Page X" 展示), 但类型不同, 在此不做转换以免误导调用方。
    """
    metadata: Dict[str, Any] = {"source": result.get("source", "unknown")}

    if "page" in result:
        metadata["page"] = result["page"]

    if "score" in result:
        metadata["score"] = result["score"]

    return Document(page_content=result["content"], metadata=metadata)


def to_documents(results: List[Dict[str, Any]]) -> List[Document]:
    """批量转换: 结果 dict 列表 → Document 列表(空列表进, 空列表出)。"""
    return [to_document(result) for result in results]


def retrieve_documents(
    question: str,
    k: int = 3,
    retriever: Any = None,
) -> List[Document]:
    """UI 链路的混合检索入口: 检索 + 适配为 Document。

    参数:
        question:  用户问题
        k:         返回结果数(与 DocSearchTool.k 语义一致)
        retriever: 可注入的检索器(测试传 Fake, 离线可复现);
                   默认取带缓存的混合检索器 —— 避免每次提问重建 BM25 索引

    返回:
        List[Document]; 知识库为空时 HybridRetriever 返回 [], 这里自然得到 [],
        不抛异常(项目容错惯例, 与 DocSearchTool 一致)。
    """
    if retriever is None:
        retriever = get_cached_hybrid_retriever()

    return to_documents(retriever.retrieve(question, k=k))


# ---------------------------------------------------------------- 构建与缓存


def _corpus_version() -> int:
    """语料版本号 = 向量库当前块数。

    只读计数, 不触发 embedding 计算, 因此远比构建 BM25 索引便宜
    —— 这是"先取版本号, 再决定是否重建"的前提。
    """
    store = Chroma(
        persist_directory=PERSIST_DIRECTORY,
        embedding_function=get_embeddings(),
    )

    return store._collection.count()


def _build_hybrid_retriever() -> HybridRetriever:
    """真实构建: 从持久化向量库构建混合检索器(默认 RRF 融合)。"""
    store = Chroma(
        persist_directory=PERSIST_DIRECTORY,
        embedding_function=get_embeddings(),
    )

    return HybridRetriever.from_chroma_store(store, fusion=rrf_fusion)


def get_cached_hybrid_retriever(
    version_fn: Optional[Callable[[], int]] = None,
    build_fn: Optional[Callable[[], HybridRetriever]] = None,
) -> HybridRetriever:
    """带缓存的混合检索器入口 —— 版本未变则复用, 版本变化则重建。

    参数:
        version_fn: 取版本号的函数, 默认 _corpus_version(真实 Chroma)
        build_fn:   构建检索器的函数, 默认 _build_hybrid_retriever(真实 Chroma)

    两个依赖都可注入 —— 测试用 Fake 即可离线验证缓存行为(与项目既有惯例一致),
    无需真实向量库。
    """
    global _CACHED_RETRIEVER, _CACHED_VERSION

    version = (version_fn or _corpus_version)()

    if _CACHED_RETRIEVER is None or _CACHED_VERSION != version:
        _CACHED_RETRIEVER = (build_fn or _build_hybrid_retriever)()
        _CACHED_VERSION = version

    return _CACHED_RETRIEVER


def clear_cache() -> None:
    """清空检索器缓存(测试用; 也可在知识库被替换后手动强制重建)。"""
    global _CACHED_RETRIEVER, _CACHED_VERSION

    _CACHED_RETRIEVER = None
    _CACHED_VERSION = None


# 注: _corpus_version / _build_hybrid_retriever 里的 Chroma 构造(4 行)与
# app/rag/retriever.py 中的两处重复。本步刻意不改动 retriever.py(控制改动面),
# 后续可在 app/rag/vector_store.py 提取 get_vector_store() 统一复用。
