# 文档加载
from pathlib import Path

from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader
)


def load_pdf(file_path):
    loader = PyPDFLoader(file_path)
    documents = loader.load()

    print(f"成功读取 {len(documents)} 页")

    for i, doc in enumerate(documents):
        print(f"\n===== 第 {i + 1} 页 =====")
        print(doc.page_content[:500])

    return documents

def load_document(file_path):

    suffix = Path(file_path).suffix.lower()

    if suffix == ".pdf":
        loader = PyPDFLoader(file_path)

    elif suffix == ".md":
        loader = TextLoader(
            file_path,
            encoding="utf-8"
        )

    else:
        raise ValueError(
            f"Unsupported file type: {suffix}"
        )

    documents = loader.load()

    print(f"成功读取 {len(documents)} 个文档")

    return documents

if __name__ == "__main__":
    load_document("data/docs/test.md")