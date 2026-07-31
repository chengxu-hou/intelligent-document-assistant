# Intelligent Document Assistant — Development Log

Last Updated: 2026-07-31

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
- [x] DocSearchTool
- [x] SummaryTool Wrapper
- [x] Calculator Tool
- [x] ExportTool Wrapper
- [x] Web Search Tool
- [x] LLM-based Tool Routing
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

## 2026-07-25

Completed:

- **DocSearchTool** — created `app/agent/tools/doc_search.py`

  Design decisions:
  - First concrete Agent Tool, wraps `app.rag.retriever.get_retriever()` into `BaseTool`
  - Accepts `query` parameter, returns structured `[{content, source, ?page}]` results
  - Error handling: empty knowledge base returns `[]` instead of crashing, so LLM can respond gracefully
  - Created `app/agent/tools/` package as the home for all concrete tools

  Interview value:
  - Concrete example of "wrapping existing logic as a tool" for Agent Runtime
  - Demonstrates error handling strategy in tool design

- **SummaryTool** — created `app/agent/tools/summary_tool.py`

  Design decisions:
  - Wraps existing `SummarySkill` without duplicating its logic
  - Provides LLM with a "summarize" capability distinct from "search"
  - Demonstrates Tool-as-Adapter pattern: existing Skill → Agent Tool

  Interview value:
  - Wrapping pattern — reuse existing modules, don't rewrite
  - DocSearch vs Summary: two tools serving different needs, LLM chooses

- **CalculatorTool** — created `app/agent/tools/calculator_tool.py`

  Design decisions:
  - Uses `ast.parse` instead of `eval()` for safe expression evaluation
  - Whitelist-based: only allows basic arithmetic operators and math functions (sqrt, sin, cos, log, etc.)
  - Supports constants `pi` and `e` for mathematical expressions
  - Zero external dependencies — purely self-contained tool

  Interview value:
  - "Tokenizer is not a calculator" — why LLMs need computation tools
  - Security: AST-based evaluation vs dangerous eval() — real interview topic
  - Demonstrates tool diversity beyond RAG (search + summary + calculator)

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

## 2026-07-31

Completed:

- **ExportTool** — created `app/agent/tools/export_tool.py`

  Design decisions:
  - Same Tool-as-Adapter pattern as SummaryTool: wraps existing `ExportSkill`, reuse don't rewrite
  - Key design problem: the LLM cannot supply full chat history, so `export_type` comes from the LLM while `chat_history` is injected by the Agent Runtime (or supplied at construction as fallback)
  - `enum` constraint on `export_type` guides the LLM to valid formats

  Interview value:
  - How to design a tool whose arguments the LLM cannot fully provide — runtime context injection

- **WebSearchTool** — created `app/agent/tools/web_search_tool.py`

  Design decisions:
  - Uses DuckDuckGo `ddgs` library — free, no API key needed (added to requirements.txt)
  - Returns structured `[{title, link, snippet}]` so the LLM can judge source credibility itself
  - Failure returns an error string as Observation instead of raising — consistent tool-failure handling
  - Lazy-imports ddgs so the agent package imports even without the dependency installed

  Interview value:
  - Tool diversity beyond RAG: web search vs document retrieval, and when to use which
  - Free search options for learning projects vs Tavily/SerpAPI in production

- **LLM-based Tool Routing** — created `app/agent/routing.py`

  Design decisions:
  - `route_with_llm()`: single-turn tool routing — LLM sees all tool schemas with `tool_choice="auto"`, decides whether to call a tool, which one, and with what args
  - Two LLM calls: tool decision → execute → answer synthesis from the Observation (exactly one ReAct iteration, stepping stone to the runtime loop)
  - Correct OpenAI protocol: AIMessage carrying tool_calls, then ToolMessage per call with matching tool_call_id
  - Found and fixed a real gap: `global_registry` was never populated — added `register_builtin_tools()` in `app/agent/tools/__init__.py` as the startup registration entry point
  - `AGENT_SYSTEM_PROMPT` and helpers are exported for reuse by the ReAct runtime

  Interview value:
  - Function Calling round trip: schema → LLM → tool_calls → execute → observation → answer
  - `tool_choice="auto"` vs forcing a tool
  - The registry bootstrap problem — who registers the tools?

Note: GitHub Models entered its scheduled retirement brownout window today (HTTP 410, temporary). Routing logic was verified with a mock LLM instead; real API verification is pending along with the ReAct Runtime Loop.

Current next task:

Implement ReAct Runtime Loop (`app/agent/agent_runtime.py`), then Milestone 1 is complete.
