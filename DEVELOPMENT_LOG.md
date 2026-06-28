# Intelligent Document Assistant — Development Log

Last Updated: 2026-06-28

---

# Project Overview

This project started as a Retrieval-Augmented Generation (RAG) document assistant and is gradually evolving into a complete AI Agent system.

Current Goal:

Transform:

RAG Assistant

into

Agent Runtime + Tool Calling + MCP-enabled Agent

while maintaining backward compatibility with the existing architecture.

---

# Current Project Status

## Completed Features

### RAG Pipeline

- PDF Loader
- Markdown Loader
- Text Splitter
- Embedding Generation
- ChromaDB Vector Store
- Semantic Retrieval
- GPT-4o Question Answering

### User Interface

- Streamlit Interface
- Document Upload
- Knowledge Base Construction
- Chat Interface

### Memory

- Multi-turn Conversation Memory
- Sliding Window History Context

### Skills

- Summary Skill
- Markdown Export Skill
- JSON Export Skill
- Skill Router

### RAG Enhancements

- Source Citation Display

### Agent Framework

- BaseTool abstraction
- ToolRegistry

---

# Current Architecture

```
User
  ↓
Streamlit UI
  ↓
Chat Module
  ↓
Retriever
  ↓
ChromaDB
  ↓
GPT-4o
  ↓
Answer
```

Current architecture is still a linear RAG pipeline.

Missing:

- Planning
- Tool Selection
- Agent Reasoning Loop
- Runtime Layer

---

# Roadmap

## Milestone 1 (Current)

Agent Runtime + Tool Calling

Goal:

Transform the project from:

RAG Assistant

into:

Autonomous Agent

Tasks:

- [x] BaseTool abstraction
- [x] Tool Registry
- [ ] DocSearchTool
- [ ] SummaryTool Wrapper
- [ ] ExportTool Wrapper
- [ ] Calculator Tool
- [ ] Web Search Tool
- [ ] LLM-based Tool Routing
- [ ] ReAct Runtime Loop

Expected Outcome:

Agent can:

```
Thought
  ↓
Action
  ↓
Observation
  ↓
Repeat
  ↓
Final Answer
```

---

## Milestone 2

MCP Integration

Tasks:

- MCP Client
- MCP Protocol Layer
- MCP Tool Provider

Expected Outcome:

External MCP tools become available inside Agent Runtime.

---

## Milestone 3

Hybrid Search & RAG Optimization

Tasks:

- BM25 Retrieval
- Hybrid Retrieval
- RRF Fusion
- Optional GraphRAG Exploration

Expected Outcome:

Improved retrieval quality.

---

## Milestone 4

Multi-Document Knowledge Base

Tasks:

- Multiple document upload
- Document management
- Metadata filtering
- Selective retrieval

---

## Milestone 5

Workflow Engine

Tasks:

- Multi-step task execution
- Agent workflow orchestration

Reason:

Workflow should be built on top of Agent Runtime.

Not before Agent Runtime.

---

## Milestone 6

Backend Separation

Tasks:

- FastAPI Backend
- Streamlit Frontend Separation

Priority: Low

Reason:

Current Streamlit MVP is sufficient.

---

# Development History

## 2026-06-10

Completed:

- Conversation Memory
- Source Citation
- Summary Skill
- Export Skill
- Skill Router

Resume Bullet #4 became valid.

Project paused afterwards due to final exams.

---

## 2026-06-28

Completed:

- **BaseTool abstraction** — created `app/agent/base_tool.py`

  Design decisions:
  - BaseTool uses class attributes (`name`, `description`, `parameters`) so each Tool is self-describing to the LLM
  - `to_openai_format()` converts Tool definition into OpenAI Function Calling format for Agent Runtime
  - `run(**kwargs)` is the execution interface; subclasses implement actual logic

  Interview value:
  - Foundation for the entire Agent system
  - Tangible example of "interface-based design" to discuss in interviews

- **Restructured project documentation:**
  - Created `CLAUDE.md` — AI assistant behavior rules, privacy, git, development workflow, teaching mode
  - Migrated behavioral rules out of `DEVELOPMENT_LOG.md` into `CLAUDE.md`
  - Kept `DEVELOPMENT_LOG.md` as pure development log + roadmap
  - Kept `README.md` as project overview
  - No business code was modified

- **ToolRegistry** — created `app/agent/registry.py`

  Design decisions:
  - Centralized registry manages all tool instances via `register()` / `execute()` / `get_openai_tools()`
  - Global singleton `global_registry` for app-wide use; standalone `ToolRegistry()` for testing
  - `get_openai_tools()` converts all registered tools to OpenAI Function Calling format in one call
  - New tools extend via registration, not modification (Open/Closed principle)

  Interview value:
  - Centralized Tool Management pattern
  - Open/Closed principle in practice
  - Decoupling LLM tool selection from tool execution

Current next task:

Implement first concrete tool — DocSearchTool.
