from app.skills.base import BaseSkill
from app.rag.retriever import get_retriever
from app.llm.model import llm


class SummarySkill(BaseSkill):

    def run(self, query):

        retriever = get_retriever()

        docs = retriever.invoke(query)

        context = "\n\n".join(
            doc.page_content
            for doc in docs
        )

        prompt = f"""
You are a document summarization assistant.

Summarize the following content clearly and concisely.

Content:
{context}

Summary:
"""

        response = llm.invoke(prompt)

        return {
            "answer": response.content,
            "sources": []
        }
