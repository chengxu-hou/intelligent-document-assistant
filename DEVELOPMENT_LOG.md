# DEVELOPMENT_LOG.md

# Intelligent Document Assistant - Development Log

Last Updated: 2026-06-27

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

# Important Instructions For AI Assistants

Before making any modifications:

1. Read README.md first.
2. Read DEVELOPMENT_LOG.md completely.
3. Understand the current project status and roadmap.
4. Continue from the current milestone.
5. Do NOT redesign the architecture unless explicitly requested.
6. Prefer incremental development.
7. Explain design rationale before coding.
8. Provide testing instructions.
9. Provide commit message suggestions.
10. Wait for user confirmation before proceeding to the next step.

---

# Privacy & Security Rules

The following files and directories MUST NOT be read, analyzed, uploaded, summarized, or referenced:

* Any files listed in .gitignore
* .env
* outputs/
* data/vector_db/
* data/docs/
* any local secrets
* any API keys
* any personal credentials

AI assistants should treat all .gitignore entries as private content.

Do not request their contents unless the user explicitly provides them.

---

# Development Workflow Rules

For every implementation step:

1. Implement only ONE small feature at a time.
2. Do not modify more than 3 files in a single step.
3. Explain why the design is chosen.
4. Add Chinese comments to important code.
5. Provide test instructions.
6. Provide a commit message.

Workflow:

Code
↓
Test
↓
User replies "继续"
↓
Next step

---

# Current Project Status

Completed Features

## RAG Pipeline

* PDF Loader
* Markdown Loader
* Text Splitter
* Embedding Generation
* ChromaDB Vector Store
* Semantic Retrieval
* GPT-4o Question Answering

## User Interface

* Streamlit Interface
* Document Upload
* Knowledge Base Construction
* Chat Interface

## Memory

* Multi-turn Conversation Memory
* Sliding Window History Context

## Skills

* Summary Skill
* Markdown Export Skill
* JSON Export Skill
* Skill Router

## RAG Enhancements

* Source Citation Display

---

# Current Architecture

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

Current architecture is still a linear RAG pipeline.

Missing:

* Planning
* Tool Selection
* Agent Reasoning Loop
* Runtime Layer

---

# Career-Oriented Development Strategy

The project is being developed for:

1. AI Application Development Internship
2. AI Agent Engineering Learning
3. Resume Project Enhancement
4. Interview Preparation

Priority is:

Engineering Understanding

>

Fancy Frameworks

The owner of this project is actively learning AI Agent development.

Explanations are preferred over code generation only.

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

* [x] BaseTool abstraction
* [ ] Tool Registry
* [ ] DocSearchTool
* [ ] SummaryTool Wrapper
* [ ] ExportTool Wrapper
* [ ] Calculator Tool
* [ ] Web Search Tool
* [ ] LLM-based Tool Routing
* [ ] ReAct Runtime Loop

Expected Outcome:

Agent can:

Thought
↓
Action
↓
Observation
↓
Repeat
↓
Final Answer

---

## Milestone 2

MCP Integration

Tasks:

* MCP Client
* MCP Protocol Layer
* MCP Tool Provider

Expected Outcome:

External MCP tools become available inside Agent Runtime.

---

## Milestone 3

Hybrid Search & RAG Optimization

Tasks:

* BM25 Retrieval
* Hybrid Retrieval
* RRF Fusion
* Optional GraphRAG Exploration

Expected Outcome:

Improved retrieval quality.

---

## Milestone 4

Multi-Document Knowledge Base

Tasks:

* Multiple document upload
* Document management
* Metadata filtering
* Selective retrieval

---

## Milestone 5

Workflow Engine

Tasks:

* Multi-step task execution
* Agent workflow orchestration

Reason:

Workflow should be built on top of Agent Runtime.

Not before Agent Runtime.

---

## Milestone 6

Backend Separation

Tasks:

* FastAPI Backend
* Streamlit Frontend Separation

Priority:

Low

Reason:

Current Streamlit MVP is sufficient.

---

# Explicit Non-Priorities

Do NOT prioritize:

* FastAPI migration
* LangGraph migration
* GraphRAG implementation
* UI beautification

until Milestone 1 is completed.

---

# Market Notes (2026)

Current high-value keywords:

* AI Agent
* Agent Runtime
* Tool Calling
* MCP
* ReAct
* Advanced RAG

Current medium-value keywords:

* LangChain
* GraphRAG
* Hybrid Search

Project development should prioritize skills that improve interview competitiveness.

---

# Interview Topics Expected

After Milestone 1:

Possible interview questions:

1. How does ReAct work?
2. How do you stop infinite loops?
3. How does Tool Calling work?
4. How do you handle tool failures?
5. Why use Agent Runtime instead of a simple RAG pipeline?

After Milestone 2:

1. What is MCP?
2. MCP vs Function Calling?
3. How are external tools registered?

After Milestone 3:

1. BM25 vs Vector Search
2. Dense Retrieval vs Sparse Retrieval
3. Why RRF works

---

# Development History

## 2026-06-10

Completed:

* Conversation Memory
* Source Citation
* Summary Skill
* Export Skill
* Skill Router

Resume Bullet #4 became valid.

Project paused afterwards due to final exams.

---

## 2026-06-28

Completed:

* BaseTool abstraction — created `app/agent/base_tool.py`

  Design decisions:
  - BaseTool uses class attributes (`name`, `description`, `parameters`) so each Tool is self-describing to the LLM
  - `to_openai_format()` converts Tool definition into OpenAI Function Calling format for Agent Runtime
  - `run(**kwargs)` is the execution interface; subclasses implement actual logic

  Interview value:
  - Foundation for the entire Agent system
  - Tangible example of "interface-based design" to discuss in interviews

Current next task:

Implement Tool Registry + first concrete tool (DocSearchTool).

---

Project resumed.

Claude Code reviewed the entire codebase and proposed the Agent Runtime roadmap.

Current development focus:

Milestone 1 - Agent Runtime + Tool Calling

Current next task:

Implement Tool Registry + first concrete tools (DocSearchTool).
