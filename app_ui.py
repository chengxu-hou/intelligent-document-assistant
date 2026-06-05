# Streamlit 界面启动入口
import os
import streamlit as st

from app.llm.chat import ask_question

st.set_page_config(
    page_title="Intelligent Document Assistant",
    page_icon="📄"
)

st.title("📄 Intelligent Document Assistant")

uploaded_file = st.file_uploader(
    "Upload a PDF document",
    type=["pdf"]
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
    st.write("Building...")

question = st.text_input(
    "Ask a question about your document:"
)

if st.button("Ask"):

    if question.strip():

        with st.spinner("Thinking..."):

            answer = ask_question(question)

        st.subheader("Answer")

        st.write(answer)