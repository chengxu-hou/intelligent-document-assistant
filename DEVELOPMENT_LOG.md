# Intelligent Document Assistant — Development Log

Last Updated: 2026-09-15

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

### MCP Integration

- MCP Protocol Layer(JSON-RPC 2.0 消息 + stdio transport,零依赖)
- MCP Client(initialize 握手 / tools/list / tools/call / 生命周期管理)
- MCP Tool Provider(远端工具 → 动态 BaseTool 适配 → ToolRegistry 批量注册)

### Hybrid Search(Milestone 3)

- BM25 检索核心(手写公式 + 中英文分词,零依赖)
- BM25 索引构建(从 ChromaDB 全量 chunks 构建,与向量库打通)
- Hybrid 混合检索(HybridRetriever: 向量 + BM25 融合,加权归一化,融合策略可插拔)
- RRF 融合(rrf_fusion: 只看排名 1/(60+rank),免疫量纲差异,零改动接入)
- 集成 Agent 链路(get_hybrid_retriever 入口 + DocSearchTool 升级为混合检索)
- UI 链路接入(hybrid_adapter: dict → Document 适配 + 按块数缓存的检索器, chat.py 引用展示逻辑零改动)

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

Milestone 1 added the Agent layer (ReAct Runtime + Tool Registry + 5 built-in tools);
Milestone 2 added the MCP layer (external MCP servers' tools become available inside the Agent Runtime).

Still missing:

- Planning
- MCP server 与真实环境联调验证(UI 配置入口)

---

# Roadmap

## Milestone 1 (Completed)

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
- [x] ReAct Runtime Loop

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

- [x] MCP Protocol Layer
- [x] MCP Client
- [x] MCP Tool Provider

Expected Outcome:

External MCP tools become available inside Agent Runtime.

✅ Milestone 2 核心代码完成(2026-08-06),测试全部通过。
待办:与真实 MCP server(如 npx 启动的官方 server)联调、UI 接入。

---

## Milestone 3

Hybrid Search & RAG Optimization

Tasks:

- [x] BM25 Retrieval(核心算法,2026-08-10)
- [x] BM25 索引构建(与向量库打通,2026-08-12)
- [x] Hybrid Retrieval(2026-08-14)
- [x] RRF Fusion(2026-08-16)
- [x] 集成 Agent 链路(DocSearchTool 升级为混合检索,2026-08-17)
- [x] UI 链路接入混合检索(2026-09-11)
- [x] 读路径重构: get_vector_store() 统一向量库入口(2026-09-15)
- [ ] Optional GraphRAG Exploration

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

## 2026-08-03

Completed:

- **ReActAgentRuntime** — created `app/agent/agent_runtime.py` + `tests/test_agent_runtime.py`

  **Milestone 1 is now complete.** The project is officially an Agent system: LLM 自主决策 → 循环调用工具 → 观察结果 → 最终答案。

  Design decisions:
  - **双终止条件防无限循环** — 正常终止:LLM 响应不含 `tool_calls` 即最终答案;兜底终止:达到 `max_iterations`(默认 5)后追加提示强制 LLM 基于已有 Observation 总结(最后一次调用不带 tools,保证输出文本)。这是 ReAct 面试必问的防失控机制
  - **消息协议** — 沿用 routing.py 验证过的 OpenAI 协议:带 `tool_calls` 的 AIMessage 原样追加,每个 call 一条 `tool_call_id` 匹配的 ToolMessage
  - **运行时上下文注入** — 解决 ExportTool 遗留问题:`chat_history` 由 Runtime 在每次 `run()` 时注入(LLM 参数优先),LLM 无需也无法提供完整历史
  - **工具失败容错** — 错误字符串作为 Observation 回传,循环不中断,由 LLM 决定重试/换工具/直接答复
  - **依赖注入便于测试** — `llm` 与 `registry` 均可注入,测试用 mock LLM 离线可复现
  - **修复 register_builtin_tools 隐藏 bug** — `registry or global_registry` 中 `ToolRegistry` 定义了 `__len__`,空实例 bool() 为 False,导致传入的独立注册表被丢弃、误用全局单例(重复注册冲突)。改用 `is None` 判断
  - **修复 routing.py 隐患** — `_parse_args` 失败时 `args` 变量未初始化会 NameError;runtime 中 args 默认 `{}`

  Testing:
  - 5 个单元测试全部通过(mock LLM,无需真实 API):多轮循环、消息协议、max_iterations 截断、工具失败容错、chat_history 注入
  - 运行: `python -m unittest tests.test_agent_runtime -v`

  Interview value:
  - ReAct 循环的完整实现与终止条件设计
  - Function Calling 消息协议(tool_call_id 匹配)的实际踩坑
  - 依赖注入如何让 Agent Runtime 可测试
  - 定义了 `__len__` 的对象 truthiness 变化导致的 `or` 短路陷阱

  Note: GitHub Models 仍处于退休宽限期(HTTP 410),真实 API 验证延后;循环逻辑已通过 mock LLM 完整验证。

## 2026-08-06

Completed (Milestone 2 — MCP Integration, core code):

- **MCP Protocol Layer** — created `app/agent/mcp/protocol.py`

  Design decisions:
  - 手写零依赖协议层(仅标准库 subprocess/threading/queue),不用官方 mcp SDK —— 学习项目目标是讲清协议本身: MCP 基于 JSON-RPC 2.0,stdio transport 就是"每行一个 JSON 消息"
  - `MCPSession` 管理子进程生命周期: reader 线程持续读 stdout 放入 inbox 队列,`request()` 按自增 id 匹配响应(丢弃通知与过期响应),`notify()` 单向发送
  - MCP stdio 与 LSP 的帧格式差异: LSP 用 Content-Length 头,MCP 用换行分隔
  - 两类错误区分: 协议错误 `MCPProtocolError`(JSON-RPC error)、连接错误 `MCPConnectionError`(超时/进程退出)

  Interview value:
  - "MCP 底层协议是什么?" → JSON-RPC 2.0 + stdio 逐行 JSON
  - 请求-响应 id 匹配、通知与请求的区别
  - 为什么 MCP 比 Function Calling 更通用(协议标准化 vs 厂商私有格式)

- **MCP Client** — created `app/agent/mcp/client.py` + `tests/test_mcp_client.py`

  Design decisions:
  - 完整握手流程: initialize 请求(携带 clientInfo/协议版本) → 校验响应(serverInfo/protocolVersion) → notifications/initialized 通知 → 缓存 tools/list
  - `call_tool()` 错误分层: isError=true 返回错误文本(Agent 作为 Observation 决策),JSON-RPC error 抛协议异常 —— 与项目工具失败容错惯例一致
  - 上下文管理器支持,测试内嵌 mock MCP server 子进程(`python -c` + buffer 读写绕过 Windows 编码问题),离线可复现

  Testing:
  - 7 个单元测试全部通过(握手 / tools/list / 调用成功 / isError / 协议错误 / 连接失败 / 关闭后调用)

- **MCP Tool Provider** — created `app/agent/mcp/tool_provider.py` + `tests/test_mcp_tool_provider.py`

  Design decisions:
  - 远端工具 {name, description, inputSchema} 与 BaseTool 三件套天然同构,`type()` 动态生成 BaseTool 子类,run() 闭包转发 tools/call —— Agent Runtime / Registry / LLM 零改动(开闭原则)
  - inputSchema 直接映射为 parameters(都是 JSON Schema),无需转换
  - 命名冲突显式报错,`prefix` 参数可规避;复用 registry 的 `is None` 判断(避开 __len__ truthiness 陷阱)

  Testing:
  - 7 个单元测试全部通过,含端到端验证: ReAct Runtime 通过 MCP 工具完成多步推理(mock LLM)

Note: GitHub Models 仍处于退休宽限期(HTTP 410),真实 API 验证延后;MCP 与真实 server 联调、UI 接入亦待后续。

## 2026-08-10

Completed (Milestone 3 — Commit 1/7):

- **BM25 检索核心** — created `app/rag/bm25_retriever.py` + `tests/test_bm25_retriever.py`

  Design decisions:
  - 手写 BM25 而非引入 rank_bm25 库 —— 学习项目目标是讲清公式本身(IDF / k1 词频饱和 / b 长度归一化),实现仅标准库,零依赖
  - Robertson-Sparck Jones 平滑 IDF `ln(1 + (N - df + 0.5) / (df + 0.5))`,k1=1.2 / b=0.75 与 Elasticsearch 默认一致
  - 零依赖分词器:英文按单词小写、中文按单字切分(生产方案为 jieba,注释中说明)
  - 索引构建预计算词频/文档频率/文档长度,检索时 O(1) 取词频;得分 ≤ 0 的结果丢弃
  - 完全向后兼容:新文件独立,不改动任何现有模块

  Testing:
  - 13 个单元测试全部通过(中英文检索、IDF 稀有词加权、长度归一化、空语料容错),全部离线可复现
  - 现有 19 个测试不受影响,全套 32 个测试通过

  Interview value:
  - "BM25 公式是什么?" → 词频饱和 + 长度归一化 + IDF 三项
  - "为什么 BM25 和向量检索互补?" → 稀疏精确匹配 vs 稠密语义匹配
  - "k1 和 b 各自控制什么?" → 词频增益递减 vs 文档长度惩罚强度

## 2026-08-12

Completed (Milestone 3 — Commit 2/7):

- **BM25 索引构建** — created `app/rag/bm25_index.py` + `tests/test_bm25_index.py`

  Design decisions:
  - 桥接层而非修改 BM25 核心 —— Open/Closed 原则:核心只认 "List[str] 语料 + 下标",
    元数据/来源由本层挂接;从 ChromaDB 全量 chunks 构建索引,与向量库打通
  - 依赖注入保证离线可测:构造函数接受 collection-like 对象(只需暴露 Chroma
    Collection 的 `get(include=[...])` 接口),测试注入 FakeCollection,无需真实向量库
  - `from_chroma_store()` 便捷入口:鸭子类型(只需 `_collection`),不强制 isinstance
    —— 便于 mock 注入,也避免模块顶层依赖 langchain_chroma
  - 结果格式与 DocSearchTool 对齐:`{content, source, page?, score}`,score 预留给
    RRF 融合排序(commit 4/7);空库返回 `[]` 不崩溃(项目容错惯例)

  Testing:
  - 8 个单元测试全部通过(结果格式/页码/未知来源兜底/空库/降序/from_chroma_store)
  - 现有 32 个测试不受影响,全套 40 个测试通过
  - 运行: `python -m unittest tests.test_bm25_index -v`

  Interview value:
  - 如何把纯算法(只认下标)桥接到真实存储(ChromaDB)而不破坏核心
  - 依赖注入 + 鸭子类型如何让存储层代码离线可测
  - 结果格式设计:为下游(融合排序/Agent Tool)预留 score 字段

## 2026-08-14

Completed (Milestone 3 — Commit 3/7):

- **Hybrid Retrieval** — created `app/rag/hybrid_retriever.py` + `tests/test_hybrid_retriever.py`

  Design decisions:
  - 编排而非改造: 不动 BM25IndexBuilder 与向量检索任何代码, 新增 HybridRetriever 只做编排
    —— 同一 collection 同时服务两侧: get() 建 BM25 索引, query() 做稠密检索(Open/Closed 原则)
  - 默认融合策略为加权归一化: 稠密距离转相似度 1/(1+d) ∈ (0,1], 稀疏 BM25 得分按当次最大值
    归一化, 再按权重相加 (fused = dense_weight*sim + sparse_weight*norm)
    —— 先解决量纲问题: 稠密 ∈ [0,1] vs BM25 无上界(可到 10+), 直接相加会淹没向量信号
  - fusion 参数可插拔: 传入自定义融合函数即可替换默认策略 —— commit 4/7 的 RRF 将借此接入,
    无需改动本模块
  - 去重与累加: 同一 chunk 两侧都可能命中, 按 content 去重且两侧加权贡献相加
    (踩坑: 初版写成"取较大者", 0.5*1.0+0.5*1.0 被短路成 0.5, 测试精确断言捕捉后修正为累加)
  - 单侧容错: 稠密失败(空库抛异常)/ 稀疏无命中时返回另一侧结果(得分保留原语义), 不崩溃
  - 结果格式与 DocSearchTool / BM25IndexBuilder 对齐: {content, source, page?, score}
  - from_chroma_store() 便捷入口与 BM25IndexBuilder 对称(鸭子类型, 懒加载路径一致)

  Testing:
  - 11 个单元测试全部通过(融合排序与精确得分/去重/单侧容错/可插拔融合/权重影响排序/
    格式对齐/量纲/空库/复用索引)
  - 现有 40 个测试不受影响, 全套 51 个测试通过
  - 运行: `python -m unittest tests.test_hybrid_retriever -v`

  Interview value:
  - "为什么混合检索?" → 稀疏精确匹配 vs 稠密语义匹配互补
  - "融合前为什么要归一化?" → 不同检索器得分量纲不同, 直接相加会失真
  - "为什么融合要用 RRF?" → 只看排名不看分数, 天然免疫量纲问题(commit 4/7 揭晓)

## 2026-08-16

Completed (Milestone 3 — Commit 4/7):

- **RRF Fusion** — created `app/rag/rrf.py` + `tests/test_rrf.py`

  Design decisions:
  - rrf_fusion 纯函数, 公式 score(d) = Σ 1/(constant + rank), constant 默认 60
    (Cormack et al. 2009, 与 Elasticsearch / Weaviate 一致)
  - 与 weighted_fusion 相同签名 (dense, sparse, k), 直接作为 HybridRetriever 的
    fusion 参数传入 —— 兑现 commit 3/7 预留的可插拔设计, 现有代码零改动(开闭原则)
  - RRF 只看排名不看分数: 免疫稠密(∈[0,1])与稀疏(0~10+)的量纲差异, 无需归一化
    —— 这正是 weighted_fusion 需要按当次最大值归一化时引入的"分布依赖"问题的答案
  - 去重累加语义与 weighted_fusion 一致(贡献相加, 不是取较大者); 单侧空时
    直接返回另一侧(排名即原序, 等价且省事); 空库返回 []
  - 测试踩坑: 单侧传 [] 会走"优雅降级"路径而非公式路径, 公式断言需保证两侧
    非空且不重叠; 并列分时排序不稳定, 断言按 content 映射而非位置

  Testing:
  - 11 个单元测试全部通过(公式精确得分/量纲免疫/去重累加/单侧容错/常数可调/
    端到端接入 HybridRetriever)
  - 现有 51 个测试不受影响, 全套 62 个测试通过
  - 运行: `python -m unittest tests.test_rrf -v`

  Interview value:
  - "为什么融合要用 RRF?" → 只看排名, 天然免疫不同检索器的量纲差异;
    排名比分数稳定 —— 得分分布会随当次查询变化, 排名却相对稳健
  - "RRF 的 constant 是什么?" → 平滑常数, 默认 60; 越大越弱化排名差距

## 2026-08-17

Completed (Milestone 3 — Commit 5/7):

- **集成 Agent 链路** — modified `app/rag/retriever.py` + `app/agent/tools/doc_search.py` + `tests/test_doc_search.py`

  Design decisions:
  - get_hybrid_retriever() 集成入口: 复用 get_retriever() 的 Chroma 构建逻辑,
    经 HybridRetriever.from_chroma_store 接线, 默认 fusion = rrf_fusion
    —— 向后兼容: get_retriever() 原样保留, chat.py / summary_skill.py 不受影响
  - DocSearchTool 从纯向量检索升级为混合检索: 精确术语(如 "GPT-4o")靠 BM25
    词法侧命中, 语义表达靠向量侧 —— 排序质量提升, 工具契约完全不变
  - 输出契约保持: 剥离内部 score 字段, LLM 可见输出仍是 content/source/page
    (变化的只是排序, 不是协议 —— 避免破坏已有 Agent 行为)
  - 容错惯例不变: 空库/异常返回 [], 不抛给 Runtime

  Testing:
  - 3 个单元测试全部通过(契约不变与参数透传/空库容错/入口接线断言 fusion)
  - 现有 62 个测试不受影响, 全套 65 个测试通过
  - 运行: `python -m unittest tests.test_doc_search -v`

  Interview value:
  - "如何把新检索器接入已有系统?" → 新增入口函数 + 最小化改动调用方,
    输出契约不变, 用测试锁定接线
  - 工具封装与内部实现解耦: LLM 只感知结果排序变好, 无需感知检索器变化

## 2026-09-11

Completed (Milestone 3 — Commit 6/7):

- **UI 链路接入混合检索** — created `app/rag/hybrid_adapter.py` + `tests/test_hybrid_adapter.py`, modified `app/llm/chat.py`

  Design decisions:
  - 契约不对齐才是真正的难点: chat.py 原走纯向量检索(LangChain Retriever →
    Document, 靠 .page_content 拼 context、靠 .metadata 拼 sources), 而
    HybridRetriever 返回 {content, source, page?, score} 的 dict —— 调用方法
    (invoke vs retrieve)与元素类型都不同, 不是"换一行函数名"能接的
  - Adapter 模式而非改写调用方: 新增一层只做形状转换(dict → Document),
    chat.py 的引用展示逻辑一行不动 —— 把改动压在适配层, 而不是 UI 下游
    (HybridRetriever 内部已有 Document → dict 的转换, 本层补上反向)
  - 缓存以向量库块数为版本键: chat.py 每次提问都取一次检索器(Streamlit 每次
    交互重跑整个脚本), 而 from_chroma_store() 构造时就全量构建 BM25 索引
    (O(语料))—— 不缓存等于每问一句重建一次索引, 在"检索优化"的里程碑里反而
    引入延迟退化。build_vector_store 是追加式写入, 块数单调增长, 故该键有效
  - 已知局限写进注释而不是假装严密: 替换文档且块数恰好不变时缓存不失效,
    后果是"检索结果不完整"而非崩溃
  - 依赖注入保持离线可测: version_fn / build_fn / retriever 三个注入点,
    测试无需真实向量库(与 BM25IndexBuilder / HybridRetriever 惯例一致)
  - 空库返回 [] 不抛异常, 与 DocSearchTool 一致(旧纯向量链路在空库时会抛)

  Testing:
  - 13 个单元测试全部通过(形状映射 / 参数透传 / 空库 / 缓存命中与失效 /
    clear_cache / 真实接线断言 RRF 融合与块数取值)
  - 现有 65 个测试不受影响, 全套 78 个测试通过
  - 运行: `python -m unittest tests.test_hybrid_adapter -v`

  Interview value:
  - "两条链路数据形状不同怎么接?" → Adapter 模式 + 单一转换点, 避免下游连锁改动
  - "为什么缓存键选块数?" → 用便宜的版本探针(O(1) count)代替昂贵的重建(O(语料));
    缓存失效策略要按业务写入模式(追加式)设计
  - 已知局限要显式说明, 而不是宣称缓存永远正确

Note: 真实 UI 端到端验证(Streamlit 上传文档 → 提问 → 引用展示)需本地运行;
单元测试已覆盖接线与形状转换。

## 2026-09-15

Completed (Milestone 3 — 读路径重构, 技术债清理):

- **提取 get_vector_store()** — modified `app/rag/vector_store.py` +
  `app/rag/retriever.py` + `app/rag/hybrid_adapter.py` + 2 个测试文件

  Design decisions:
  - 单一真相来源: "打开已持久化的库"这段 4 行原先在 retriever.py(2 处)与
    hybrid_adapter.py(2 处)各写一遍, PERSIST_DIRECTORY 常量也重复 3 份 ——
    任何一处要改(M4 的元数据过滤、持久化目录可配置化)都得同步改 4 遍,
    现在收敛为一次函数调用
  - 读写分工: build_vector_store() 是写入路径(切分 → embedding → 落库),
    get_vector_store() 是读取路径(只打开已有库) —— 这也正是 M4 元数据过滤
    将来要落地的唯一入口(过滤条件只需在这里加一次)
  - 行为不变优先于"顺手变快": 刻意不做 lru_cache ——
    hybrid_adapter._corpus_version() 需要每次读到"当前"块数, 把 store 实例
    缓存起来是语义变化而不是重构。重构的验收标准是"行为是否改变",
    一旦混入优化就失去了这个验收手段, 两件事必须分开
  - 依赖方向: split_documents 改为函数内懒加载 —— 切分/解析(PyPDF、
    text splitters)是写入路径专属依赖, 读取路径(retriever / hybrid_adapter /
    chat.py / doc_search)不该被它拖累
  - 改动面权衡: 本次触及 5 个文件, 超出"每步 ≤3 文件"的惯例。
    原因是拆成两次提交会让代码停在"两条打开库的路并存"的中间态,
    比超一个数字更糟 —— 故按一次原子提交处理
  - 测试补丁点随接线移动(retriever.Chroma / hybrid_adapter.Chroma →
    vector_store.Chroma): patch 点移动本身就是接线变更的体现, 不是附带损害

  Testing:
  - 全套 78 个测试通过, 重构前后一致(用例数与断言均未改动 —— 纯提取不改行为)
  - 额外做导入冒烟: retriever / hybrid_adapter / chat / agent.tools / app_ui
    均无循环导入
  - 运行: `python -m unittest tests.test_doc_search tests.test_hybrid_adapter -v`

  Interview value:
  - "什么时候该提取重复代码?" → 当重复的份数会乘到下几处修改上时。
    本例的触发条件很明确: M4 加元数据过滤要改 4 处 → 提取后改 1 处
  - "重构和优化的边界在哪?" → 重构的验收是行为不变; 把 lru_cache 这类优化
    混进重构, 就没法再用"行为是否改变"来验收 —— 拆成两个提交才验收得动
  - 读写路径分离: 打开库与写入库的依赖集不同, 分离后读路径可以更轻
    (这是"接口隔离"在模块依赖上的体现)

## Next Task

Milestone 3: Hybrid Search & RAG Optimization(进行中,Commit 7/7)

- Optional GraphRAG Exploration(评估是否值得引入)
- MCP server 与真实环境联调验证(UI 配置入口, Milestone 2 遗留)

Expected Outcome: Improved retrieval quality.
