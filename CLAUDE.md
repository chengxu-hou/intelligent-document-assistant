# CLAUDE.md — Intelligent Document Assistant

## Project Context

A RAG-based document question-answering system, gradually evolving into an AI Agent system.

**Current Phase:** Milestone 3 — Hybrid Search & RAG Optimization (in progress: BM25 core ✅, index ✅, hybrid retrieval ✅, RRF fusion ✅, agent integration ✅, UI chat path integration ✅, 读路径重构 get_vector_store() ✅, commit 6/7)

## Before You Begin

Before making any modifications, the AI assistant must:

1. **Read README.md** — understand project overview, structure, and tech stack
2. **Read DEVELOPMENT_LOG.md completely** — understand current status, roadmap, and completed work
3. **Identify the current milestone** — continue from where the project left off, do not skip ahead
4. **Follow the Development Workflow** — see section below
5. **Do not redesign the architecture** — unless explicitly requested by the user

---

## Privacy Rules

### Forbidden Files and Directories

The following files and directories must **never** be read, analyzed, uploaded, summarized, or referenced:

| Path | Description |
|------|-------------|
| `.env` | Environment variables, contains API Keys |
| `outputs/` | Generated export files |
| `logs/` | Log files |
| `data/vector_db/` | ChromaDB vector store persistence |
| `data/docs/` | User-uploaded documents |
| Any file listed in `.gitignore` | All entries treated as private content |

### Forbidden Actions

- ❌ Print, output, store, or reference any API Keys, Tokens, or Secrets
- ❌ Read or analyze any file inside the above directories
- ❌ Request the user to provide content from the above directories
- ❌ Reference specific content from the above directories in conversation

> **Rule:** All `.gitignore` entries are treated as private. Do not request their contents unless the user explicitly provides them.

---

## Git Rules

### Allowed Operations

| Command | Purpose |
|---------|---------|
| `git status` | Check working tree status |
| `git diff` | Review unstaged changes |
| `git add` | Stage changes |
| `git commit` | Commit staged changes |

### Forbidden Operations

| Command | Description |
|---------|-------------|
| `git push` | **Never push without explicit user approval** |

### Recommended Practices

- Review staged changes with `git diff --cached` before committing
- Provide clear, concise commit messages
- Do **not** use `--no-verify` to skip hooks

---

## Development Workflow

### Core Constraints

| Rule | Description |
|------|-------------|
| **One feature at a time** | Implement only one small feature per step |
| **File limit** | Modify at most 3 files per step |
| **Explain before coding** | State design rationale before writing code |
| **Chinese comments** | Add Chinese comments to important code for learning clarity |
| **Test instructions** | Provide reproducible test steps and expected results |
| **Commit message** | Suggest a commit message with each change |
| **Wait for confirmation** | Wait for the user to reply "继续" before proceeding |

### Workflow

```
Code → Test → User replies "继续" → Next step
```

### Output Template Per Step

1. **Design rationale** — Why this approach? What were the alternatives?
2. **Implementation** — One feature, ≤ 3 files
3. **Test instructions** — How to run and verify
4. **Commit message suggestion** — Concise and descriptive
5. **Wait for user confirmation** — Proceed only after user says "继续"

### Architecture Principles

- **Incremental development** — Build on existing architecture, do not rewrite
- **Backward compatibility** — New code must not break existing functionality
- **Open/Closed principle** — Extend via new modules, not by modifying existing ones

---

## Teaching Mode

This project is built for AI application learning and interview preparation. **Engineering understanding > fancy frameworks.**

Every implementation must cover these four dimensions:

### Explain Why

- Why this design over alternatives?
- Why now and not later?
- What were the trade-offs and the final decision?

### Explain How

- How does the mechanism work?
- What is the key code logic?
- How does data flow between modules?

### Industry Usage

- How do production systems solve this?
- What are the best practices and common pitfalls?

### Interview Questions

- What interview questions could this implementation trigger?
- How to answer concisely?
- Which software design principles (SOLID, Open/Closed, etc.) does this demonstrate?

---

## Design Principles

### Explicit Non-Priorities

Before Milestone 3 (Hybrid Search & RAG Optimization) is complete, **do not** prioritize:

- ❌ FastAPI backend migration
- ❌ LangGraph migration
- ❌ GraphRAG implementation
- ❌ UI beautification

### Skill Priority (2026)

**High value (interview competitiveness):**
AI Agent · Agent Runtime · Tool Calling · MCP · ReAct · Advanced RAG

**Medium value:**
LangChain · GraphRAG · Hybrid Search

---

## Interview Preparation

### After Milestone 1

1. How does ReAct work? (Thought/Action/Observation loop)
2. How do you prevent infinite loops? (max iterations, token limits, anomaly detection)
3. How does Tool Calling work? (OpenAI Function Calling mechanism)
4. How do you handle tool failures? (retry, fallback, error propagation to LLM)
5. Why Agent Runtime over a simple RAG pipeline?

### After Milestone 2

1. What is MCP and what problem does it solve?
2. MCP vs Function Calling — differences and relationship?
3. How are external tools registered in the Agent system?

### After Milestone 3

1. BM25 vs vector search — why hybrid retrieval?
2. Dense retrieval vs sparse retrieval?
3. Why does RRF (Reciprocal Rank Fusion) work?
