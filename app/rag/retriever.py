# 检索逻辑
from langchain_chroma import Chroma

from app.rag.embedding import get_embeddings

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


if __name__ == "__main__":

    retriever = get_retriever()

    query = "What is Waterfall Model?"

    results = retriever.invoke(query)

    print(f"\n问题: {query}\n")

    for i, doc in enumerate(results, start=1):
        print(f"\n===== Result {i} =====")
        print(doc.page_content[:500])