# LLM 交互逻辑
import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from app.llm.prompt import RAG_PROMPT
from app.rag.retriever import get_retriever

load_dotenv()

llm = ChatOpenAI(
    model="openai/gpt-4o",
    openai_api_key=os.getenv("OPENAI_API_KEY"),
    openai_api_base=os.getenv("OPENAI_API_BASE"),
    temperature=0.7
)

def ask_question(
    question: str,
    chat_history=None
    ):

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