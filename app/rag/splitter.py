# 文本切分
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.rag.loader import load_document


def split_documents(file_path):

    documents = load_document(file_path)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )

    chunks = splitter.split_documents(documents)

    print(f"原始页数: {len(documents)}")
    print(f"切分后Chunk数量: {len(chunks)}")

    print("\n===== 第一个Chunk =====")
    print(chunks[0].page_content)

    return chunks


if __name__ == "__main__":
    split_documents("data/docs/test.md")