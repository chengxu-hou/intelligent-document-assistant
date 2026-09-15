# 📄 Intelligent Document Assistant

<div align="center">

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-🦜-lightgreen)
![LLM](https://img.shields.io/badge/LLM-OpenAI%20%7C%20Any%20LLM-green)
![ChromaDB](https://img.shields.io/badge/ChromaDB-FC6E6E?logo=chroma)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)

**An AI-powered document assistant — upload documents, ask questions, get answers with citations.**  
_Evolving from a RAG pipeline into a full AI Agent system._

</div>

---

## ✨ Features

| Category | Feature | Status |
|----------|---------|--------|
| 📥 **Ingestion** | PDF & Markdown document upload | ✅ |
| 🧠 **RAG Pipeline** | Text splitting, embedding, vector storage, semantic retrieval | ✅ |
| 💬 **Conversation** | Multi-turn chat with sliding-window memory | ✅ |
| 🔗 **Citations** | Source tracking per retrieved chunk | ✅ |
| 🛠️ **Skills** | Summary, Markdown export, JSON export | ✅ |
| 🤖 **Agent Runtime** | BaseTool abstraction + ToolRegistry + LLM Tool Routing | ✅ |
| 🔧 **Agent Tools** | DocSearch, Summary, Calculator, Export, Web Search | ✅ |
| 🔁 **ReAct Loop** | Thought → Action → Observation → Final Answer | ✅ |
| 🔌 **MCP Integration** | MCP Client + Protocol Layer + Tool Provider (stdio, JSON-RPC 2.0) | ✅ |
| 🔍 **Hybrid Search** | BM25 核心 + ChromaDB 索引 + 混合检索(RRF 融合,策略可插拔) + 已接入 Agent 与 UI 两条检索链路 | ✅ |

### 🔮 Planned

- Hybrid search (BM25 + Vector) — BM25 核心 ✅,索引构建 ✅,混合检索 ✅,RRF 融合 ✅,集成 Agent 链路 ✅,接入 UI 链路 ✅
- Multi-document management
- Workflow engine

---

## 🏗️ Architecture

```
         ┌──────────────────────┐
         │      User (Web)      │
         └──────────┬───────────┘
                    │
         ┌──────────▼───────────┐
         │   Streamlit UI       │
         │   (app_ui.py)        │
         └──────────┬───────────┘
                    │
         ┌──────────▼───────────┐
         │   Chat Module        │
         │   (llm/chat.py)      │
         └──────┬──────────┬────┘
                │          │
         ┌──────▼──┐  ┌────▼────────┐
         │  Skill  │  │  RAG        │
         │  Router │  │  Retriever  │
         └─────────┘  └───┬─────────┘
                          │
                  ┌───────▼────────┐
                  │   ChromaDB     │
                  │  (Vector DB)   │
                  └───────┬────────┘
                          │
                  ┌───────▼────────┐
                  │   GPT-4o       │
                  │  (LLM via      │
                  │  GitHub Models)│
                  └───────┬────────┘
                          │
         ┌────────────────▼────────────────┐
         │         Answer + Sources        │
         └─────────────────────────────────┘
```

### ✅ Agent Architecture (Milestone 1)

```
         ┌──────────────────────┐
         │         User         │
         └──────────┬───────────┘
                    │
         ┌──────────▼───────────┐
         │   Agent Runtime      │
         │   (ReAct Loop)       │
         └──────┬──────────┬────┘
                │          │
         ┌──────▼──┐  ┌────▼────────┐
         │  LLM    │  │  Tool       │
         │ (Brain) │  │  Registry   │
         └─────────┘  └───┬─────────┘
                          │
            ┌─────────────┼─────────────┐
            │             │             │
         ┌──▼──┐    ┌─────▼──┐   ┌──────▼─┐
         │RAG  │    │Calculat│   │Web     │
         │Tool │    │or Tool │   │Search  │
         └─────┘    └────────┘   └────────┘
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Language** | Python 3.12 |
| **LLM** | OpenAI (extensible to other LLMs via LangChain) |
| **Framework** | LangChain |
| **Vector DB** | ChromaDB |
| **Embedding** | text-embedding-3-small |
| **Sparse Retrieval** | BM25(手写实现,零依赖,从 ChromaDB 构建索引) + HybridRetriever(RRF 融合,只按排名免疫量纲) |
| **UI** | Streamlit |
| **PDF** | PyPDF |

---

## 📁 Project Structure

```
intelligent-document-assistant/
├── app/
│   ├── agent/            # Agent Runtime (evolving)
│   │   ├── base_tool.py  #   - BaseTool abstraction
│   │   ├── registry.py   #   - Tool Registry
│   │   ├── routing.py    #   - LLM-based tool routing
│   │   ├── tools/        #   - Concrete tools (5 built-in)
│   │   └── mcp/          #   - MCP client, protocol layer, tool provider
│   ├── llm/              # LLM setup, prompts, chat logic
│   ├── rag/              # RAG pipeline (loader, splitter, retriever, vector store)
│   │   ├── hybrid_retriever.py  # - Dense + sparse fusion retrieval
│   │   ├── hybrid_adapter.py    # - dict → Document adapter for the UI path (cached)
│   │   ├── rrf.py               # - RRF fusion strategy (rank-only, pluggable)
│   │   ├── vector_store.py      # - Ingestion write path + get_vector_store() read entry
│   └── skills/           # Skill framework (summary, export)
├── data/                 # User docs & vector DB (gitignored)
├── outputs/              # Generated exports (gitignored)
├── .env                  # API Keys (gitignored)
├── app_ui.py             # Streamlit entry point
├── CLAUDE.md             # AI assistant behavior rules
├── DEVELOPMENT_LOG.md    # Development history & roadmap
└── README.md             # This file
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.12
- GitHub Models access (or OpenAI API key)

### Setup

```bash
# 1. Clone
git clone https://github.com/your-username/intelligent-document-assistant.git
cd intelligent-document-assistant

# 2. Create virtual environment
conda create -n rag_env python=3.12
conda activate rag_env

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
# Create .env file:
#   OPENAI_API_KEY=your_api_key
#   OPENAI_API_BASE=https://models.github.ai/inference

# 5. Run
streamlit run app_ui.py
```

### Usage

1. **Upload** a PDF or Markdown document
2. **Build** the knowledge base (one click)
3. **Ask** questions about the document
4. **View** answers with source citations
5. **Export** chat history (Markdown / JSON)

---

## 📖 Documentation

| File | Purpose |
|------|---------|
| `README.md` | Project overview & setup |
| `DEVELOPMENT_LOG.md` | Progress tracking & roadmap |
| `CLAUDE.md` | AI assistant development rules |

---

## 🧪 Planned Milestones

```
Milestone 1: Agent Runtime + Tool Calling  ✅
Milestone 2: MCP Integration               ✅
Milestone 3: Hybrid Search & RAG Optimization  ◀── Current
Milestone 4: Multi-Document Knowledge Base
Milestone 5: Workflow Engine
Milestone 6: Backend Separation (FastAPI)
```

---

## 👤 Author

Developed as a personal learning project for exploring RAG systems, AI Agents, and LLM application development.
