# Intelligent Document Assistant

An AI-powered document assistant that enables conversational question answering over uploaded documents using Retrieval-Augmented Generation (RAG).

## Features

* Upload PDF and Markdown documents through a web interface
* Automatically build a vector-based knowledge base
* Retrieve relevant document content using semantic search
* Generate context-aware answers with GPT-4o
* Interactive Streamlit-based user interface

## Tech Stack

* Python
* LangChain
* OpenAI GPT-4o (GitHub Models)
* ChromaDB
* Streamlit
* PyPDF
* FastAPI (planned)

## Architecture

```text
User Uploads Document (PDF / Markdown)
        ↓
Document Loader
        ↓
Text Splitter
        ↓
Embedding Model
        ↓
ChromaDB Vector Store
        ↓
Retriever
        ↓
GPT-4o
        ↓
Answer Generation
```

## Project Structure

```text
intelligent-document-assistant/
├── app/
│   ├── rag/
│   ├── llm/
│   ├── skills/
│   └── api/
├── data/
├── outputs/
├── logs/
├── app_ui.py
├── requirements.txt
└── README.md
```

## Getting Started

### Clone the Repository

```bash
git clone <repository-url>
cd intelligent-document-assistant
```

### Create Virtual Environment

```bash
conda create -n rag_env python=3.12
conda activate rag_env
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Configure Environment Variables

Create a `.env` file:

```env
OPENAI_API_KEY=your_api_key
OPENAI_API_BASE=https://models.github.ai/inference
```

### Run the Application

```bash
streamlit run app_ui.py
```

## Current Status

### Completed (MVP)

* PDF and Markdown document upload
* Knowledge base construction
* Semantic retrieval with ChromaDB
* GPT-4o powered question answering
* Streamlit user interface

### Planned Improvements

* Source citation display
* Structured export tools
* MCP integration
* Multi-document knowledge base management

## Author

Developed as a personal learning project for exploring RAG systems, AI Agents, and LLM application development.
