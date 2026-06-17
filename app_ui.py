# Streamlit 界面启动入口
import os
import streamlit as st

from app.rag.vector_store import build_vector_store
from app.llm.chat import ask_question

if "kb_ready" not in st.session_state:
    st.session_state.kb_ready = False

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

st.set_page_config(
    page_title="Intelligent Document Assistant",
    page_icon="📄"
)

st.title("📄 Intelligent Document Assistant")

uploaded_file = st.file_uploader(
    "Upload a document",
    type=["pdf", "md"]
)

if uploaded_file:

    save_path = os.path.join(
        "data/docs",
        uploaded_file.name
    )

    with open(save_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    st.success(f"Uploaded: {uploaded_file.name}")

if st.button("Build Knowledge Base"):

    with st.spinner("Building knowledge base..."):

        build_vector_store(save_path)

    st.success("Knowledge Base Built Successfully!")

    st.session_state.kb_ready = True

if st.session_state.kb_ready:

    st.divider()

    question = st.text_input(
        "Ask a question about the uploaded document:"
    )

    if st.button("Ask"):

        if question.strip():

            with st.spinner("Thinking..."):

                result = ask_question(
                    question,
                    st.session_state.chat_history
                )

                answer = result["answer"]

                sources = result["sources"]

                st.session_state.chat_history.append(
                    {
                        "question": question,
                        "response": answer,
                        "sources": sources
                    }
                )

            st.subheader("Answer")

            st.write(answer)

            st.subheader("Sources")

            for source in sources:
                
                st.write(
                    f"{source['source']} | Page {source['page']}"
                )

            st.divider()

            st.subheader("Chat History")

            for chat in reversed(
                st.session_state.chat_history
            ):

                st.markdown(
                    f"**Q:** {chat['question']}"
                )

                st.markdown(
                    f"**A:** {chat['response']}"
                )

                if "sources" in chat:

                    for source in chat["sources"]:

                        st.caption(
                            f"📄 {source['source']} | Page {source['page']}"
                        )

                st.divider()
            