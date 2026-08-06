"""
MCP (Model Context Protocol) 集成包 — Milestone 2

分层结构(与里程碑任务一一对应):
  - protocol.py       MCP Protocol Layer: JSON-RPC 2.0 消息 + stdio transport
  - client.py         MCP Client: 握手 / tools/list / tools/call / 生命周期
  - tool_provider.py  MCP Tool Provider: 远端工具 → BaseTool → ToolRegistry
"""
