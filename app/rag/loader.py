# 文档加载
from langchain_community.document_loaders import PyPDFLoader


def load_pdf(file_path):
    loader = PyPDFLoader(file_path)
    documents = loader.load()

    print(f"成功读取 {len(documents)} 页")

    for i, doc in enumerate(documents):
        print(f"\n===== 第 {i + 1} 页 =====")
        print(doc.page_content[:500])

    return documents


if __name__ == "__main__":
    load_pdf("data/docs/test.pdf")