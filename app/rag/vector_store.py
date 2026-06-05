# ChromaDB操作
from langchain_chroma import Chroma

from app.rag.splitter import split_documents
from app.rag.embedding import get_embeddings


PDF_PATH = "data/docs/test.pdf"

PERSIST_DIRECTORY = "data/vector_db"


def build_vector_store():

    chunks = split_documents(PDF_PATH)

    embeddings = get_embeddings()

    vector_store = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=PERSIST_DIRECTORY
    )

    print(f"成功写入 {len(chunks)} 个文档块")

    return vector_store


if __name__ == "__main__":
    build_vector_store()