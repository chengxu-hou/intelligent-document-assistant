# LLM 交互逻辑
import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from app.llm.prompt import RAG_PROMPT
from app.llm.model import llm
from app.rag.retriever import get_retriever
from app.skills.router import route_query

load_dotenv()


def ask_question(
    question: str,
    chat_history=None
    ):

    skill = route_query(question)

    if skill:

        if skill.__class__.__name__ == "ExportSkill":

            return skill.run(
                chat_history or []
            )

        return skill.run(question)

    retriever = get_retriever()

    docs = retriever.invoke(question)

    context = "\n\n".join(
        doc.page_content
        for doc in docs
    )

    history_text = ""

    if chat_history:
        
        for chat in chat_history[-3:]:

            history_text += (
                f"User: {chat['question']}\n"
                f"Assistant: {chat['response']}\n\n"
            )

    prompt = RAG_PROMPT.format(
        history=history_text,
        context=context,
        question=question
    )

    response = llm.invoke(prompt)

    sources = []

    for doc in docs:

        source = doc.metadata.get(
            "source",
            "Unknown"
        )

        page = doc.metadata.get(
            "page",
            "N/A"
        )

        sources.append(
            {
                "source": source,
                "page": page
            }
        )

    return {
        "answer": response.content,
        "sources": sources
    }    


if __name__ == "__main__":

    question = "What is Waterfall Model?"

    answer = ask_question(question)

    print("\nQuestion:")
    print(question)

    print("\nAnswer:")
    print(answer)