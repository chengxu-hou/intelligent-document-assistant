# 向量化
import os

from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings

load_dotenv()


def get_embeddings():
    return OpenAIEmbeddings(
        model="openai/text-embedding-3-small",
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_api_base=os.getenv("OPENAI_API_BASE")
    )


if __name__ == "__main__":
    embeddings = get_embeddings()

    vector = embeddings.embed_query("Hello World")

    print(f"向量维度: {len(vector)}")
    print(vector[:5])