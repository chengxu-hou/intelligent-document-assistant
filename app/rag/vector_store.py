# ChromaDB操作
import shutil
import os

from langchain_chroma import Chroma

from app.rag.embedding import get_embeddings


PERSIST_DIRECTORY = "data/vector_db"


def build_vector_store(file_path):

    # 懒加载: 切分/解析是"写入路径"专属的依赖(PyPDF、text splitters)。
    # 放在函数内导入, 读取路径(get_vector_store)就不会被这套依赖拖累。
    from app.rag.splitter import split_documents

    # if os.path.exists(PERSIST_DIRECTORY):
    #    shutil.rmtree(PERSIST_DIRECTORY)

    chunks = split_documents(file_path)

    embeddings = get_embeddings()

    vector_store = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=PERSIST_DIRECTORY
    )

    print(f"成功写入 {len(chunks)} 个文档块")

    return vector_store


def get_vector_store():
    """打开已持久化的 ChromaDB 向量库 —— 读取路径的唯一入口。

    与 build_vector_store() 的分工:
      - build_vector_store(): 写入路径 —— 切分 → embedding → 落库
      - get_vector_store():   读取路径 —— 只打开已有库供检索/计数使用。
        embedding_function 在这里只是"待用"的, 构造时不计算任何向量,
        真正计算发生在 query 时。

    为什么提取(单一真相来源):
      "打开那个持久化库"原先在 retriever.py(2 处)与 hybrid_adapter.py(2 处)
      各写了一遍, 连同 PERSIST_DIRECTORY 常量重复了 3 份。任何一处要改
      (如 Milestone 4 的元数据过滤、持久化目录可配置化)都得同步改 4 遍。
      收敛到一处后, 调用方只表达"我要那个库", 不再关心怎么打开。

    注: 每次调用返回新实例, 不做缓存 —— 与提取前的语义保持一致,
    例如 hybrid_adapter._corpus_version() 需要每次读到"当前"块数。
    """
    return Chroma(
        persist_directory=PERSIST_DIRECTORY,
        embedding_function=get_embeddings()
    )


if __name__ == "__main__":

    build_vector_store(
        "data/docs/test.md"
    )