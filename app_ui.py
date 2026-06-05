# Streamlit 界面启动入口
import streamlit as st

from app.llm.chat import ask_question

st.set_page_config(
    page_title="Intelligent Document Assistant",
    page_icon="📄"
)

st.title("📄 Intelligent Document Assistant")

question = st.text_input(
    "Ask a question about your document:"
)

if st.button("Ask"):

    if question.strip():

        with st.spinner("Thinking..."):

            answer = ask_question(question)

        st.subheader("Answer")

        st.write(answer)