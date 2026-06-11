# ChromaDB操作
import shutil
import os

from langchain_chroma import Chroma

from app.rag.splitter import split_documents
from app.rag.embedding import get_embeddings


PERSIST_DIRECTORY = "data/vector_db"


def build_vector_store(file_path):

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


if __name__ == "__main__":

    build_vector_store(
        "data/docs/test.md"
    )