# Intelligent Document Assistant

An AI-powered document assistant that enables conversational question answering over uploaded documents using Retrieval-Augmented Generation (RAG).

## Features

* Upload PDF and Markdown documents through a web interface
* Automatically build a vector-based knowledge base using ChromaDB
* Perform semantic retrieval and context-aware question answering
* Support multi-turn conversations with sliding-window memory
* Display source citations for retrieved document chunks
* Route user requests through a modular Skill framework
* Generate document summaries via Summary Skill
* Export chat history to Markdown and JSON formats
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
User Uploads Document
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
Conversation Memory
        ↓
Skill Router
        ↓
LLM (GPT-4o)
        ↓
Answer / Summary / Export
```


## Project Structure

```text
intelligent-document-assistant/
├── app/
│   ├── __init__.py
│   │
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── model.py
│   │   ├── prompt.py
│   │   └── chat.py
│   │
│   ├── rag/
│   │   ├── __init__.py
│   │   ├── loader.py
│   │   ├── splitter.py
│   │   ├── embedding.py
│   │   ├── vector_store.py
│   │   └── retriever.py
│   │
│   ├── skills/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── router.py
│   │   ├── summary_skill.py
│   │   └── export_skill.py
│
├── data/
│   ├── docs/
│   └── vector_db/
│
├── outputs/
│
├── app_ui.py
├── requirements.txt
├── .gitignore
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

### Completed

* PDF and Markdown document ingestion
* Automated knowledge base construction with ChromaDB
* Semantic retrieval and context-aware question answering
* Multi-turn conversation memory using sliding-window context management
* Source citation support for retrieved document chunks
* Modular Skill framework with dynamic query routing
* Document summarization capability via Summary Skill
* One-click export of chat history to Markdown and JSON formats
* Interactive Streamlit-based user interface

### Planned Improvements

* LLM-based Skill Routing
* Workflow Engine for Multi-Step Task Execution
* Tool Calling Integration
* MCP (Model Context Protocol) Support
* Multi-Document Knowledge Base Management
* Hybrid Search and RAG Optimization (RRF / GraphRAG)
* Agent Runtime Architecture

## Author

Developed as a personal learning project for exploring RAG systems, AI Agents, and LLM application development.
