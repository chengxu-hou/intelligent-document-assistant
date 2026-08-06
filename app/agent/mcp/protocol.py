"""
MCP Protocol Layer — MCP 协议的底层实现

职责:
  1. JSON-RPC 2.0 消息的构造与解析(MCP 协议基于 JSON-RPC 2.0)
  2. stdio transport: 管理 MCP server 子进程,
     逐行读写 JSON 消息, 按请求 id 匹配"请求 → 响应"
  3. 定义 MCP 方法名常量与协议错误类型

为什么手写而不是用官方 mcp SDK:
  - 学习项目的目标是讲清楚 MCP 协议本身:
    面试问 "MCP 底层是什么?" → "基于 JSON-RPC 2.0 的协议,
    stdio 传输就是逐行 JSON 消息通过 stdin/stdout 交换"
  - 零外部依赖, 仅用标准库(subprocess + threading + queue)
  - 官方 SDK 的 SSE / HTTP 传输、认证等能力, 后续按需引入

MCP stdio transport 关键点(与 LSP 的区别):
  - LSP 使用 "Content-Length 头 + 内容体" 的帧格式;
  - MCP stdio 更简单: 每个 JSON-RPC 消息独占一行, 以 \\n 分隔
  - 客户端必须先发 initialize 请求完成握手, 之后才能发其他请求
"""

import json
import os
import queue
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional

# === MCP 协议常量 ===

# JSON-RPC 协议版本(MCP 基于 JSON-RPC 2.0)
JSONRPC_VERSION = "2.0"
# 客户端声明的 MCP 协议版本;实际生效版本由 server 在 initialize 响应中决定
PROTOCOL_VERSION = "2024-11-05"

# MCP 方法名(MCP 规范定义)
METHOD_INITIALIZE = "initialize"                      # 握手: 协商协议版本与能力
METHOD_INITIALIZED_NOTIFICATION = "notifications/initialized"  # 通知: 握手完成
METHOD_TOOLS_LIST = "tools/list"                      # 获取服务器工具列表
METHOD_TOOLS_CALL = "tools/call"                      # 调用远端工具

# JSON-RPC 标准错误码
ERROR_METHOD_NOT_FOUND = -32601
ERROR_INVALID_REQUEST = -32600


class MCPProtocolError(Exception):
    """MCP 协议层错误 — server 返回 JSON-RPC error 响应时抛出

    属性:
        message: 错误描述(来自 server)
        code: JSON-RPC 错误码
    """

    def __init__(self, message: str, code: Optional[int] = None):
        super().__init__(message)
        self.code = code


class MCPConnectionError(Exception):
    """MCP 连接层错误 — 进程启动失败 / 通信超时 / 连接已关闭"""


class MCPSession:
    """MCP 会话 — 单个 MCP server 的 stdio 连接

    这是整个 MCP 集成的传输层:
      - connect(): 以子进程方式启动 MCP server(stdin/stdout 管道)
      - request(): 发请求并等待匹配 id 的响应(JSON-RPC 请求/响应模式)
      - notify():  发通知, 不等待响应(JSON-RPC 通知模式)
      - close():   终止 server 进程, 释放资源

    线程模型:
      - 后台 reader 线程持续读取 stdout, 把每条 JSON 消息放入 inbox 队列;
      - request() 在 inbox 中轮询匹配自己 id 的消息(同时丢弃通知/过期响应);
      - 写入只在主线程发生, 因此无需锁。
    """

    def __init__(
        self,
        command: str,
        args: Optional[List[str]] = None,
        env: Optional[Dict[str, str]] = None,
        timeout: float = 10.0,
    ):
        """初始化会话配置(不立即启动进程)

        参数:
            command: MCP server 的启动命令(如 "python"、"npx")
            args: 启动参数(如 ["-c", "server_script"] 或 ["mcp-server-pkg"])
            env: 附加环境变量(会与 os.environ 合并)
            timeout: 请求响应超时秒数
        """
        self._command = command
        self._args = list(args or [])
        self._env = dict(os.environ, **(env or {}))
        self._timeout = timeout

        self._proc: Optional[subprocess.Popen] = None
        self._inbox: "queue.Queue[Dict]" = queue.Queue()
        self._next_id = 0
        self._reader: Optional[threading.Thread] = None
        self._closed = False

    # === 连接生命周期 ===

    def connect(self) -> "MCPSession":
        """启动 MCP server 子进程并开启 reader 线程

        异常:
            MCPConnectionError: 进程启动失败(命令不存在等)
        """
        if self._closed:
            raise MCPConnectionError("Cannot connect: session is closed")

        try:
            # text 模式 + utf-8: 父进程侧统一用文本行交互
            self._proc = subprocess.Popen(
                [self._command, *self._args],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                # stderr 单独管道, 避免与 stdout 混流破坏 JSON 逐行解析
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                env=self._env,
            )
        except FileNotFoundError as e:
            raise MCPConnectionError(
                f"Failed to launch MCP server '{self._command}': {e}"
            ) from e

        # 后台 reader 线程: 持续读取 stdout 消息, 直到 EOF(server 退出)
        self._reader = threading.Thread(
            target=self._read_loop, name="mcp-reader", daemon=True
        )
        self._reader.start()
        return self

    def _read_loop(self) -> None:
        """reader 线程: 逐行读取 stdout, 解析为 JSON 后放入 inbox

        每行一个 JSON-RPC 消息是 MCP stdio transport 的规范;
        非 JSON 行(如 server 的日志输出)直接忽略, 不中断连接。
        """
        assert self._proc is not None and self._proc.stdout is not None
        while True:
            line = self._proc.stdout.readline()
            if not line:  # EOF: server 进程已退出
                break
            line = line.strip()
            if not line:
                continue
            try:
                self._inbox.put(json.loads(line))
            except json.JSONDecodeError:
                # 忽略非 JSON 行(server 可能向 stdout 打了日志)
                continue

    # === 消息收发 ===

    def _new_id(self) -> int:
        """分配自增请求 id(JSON-RPC 请求-响应匹配的依据)"""
        request_id = self._next_id
        self._next_id += 1
        return request_id

    def _write(self, payload: Dict) -> None:
        """写一条 JSON 消息到 stdin(末尾换行 = MCP stdio 帧分隔)"""
        assert self._proc is not None and self._proc.stdin is not None
        try:
            self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self._proc.stdin.flush()
        except (BrokenPipeError, ValueError) as e:
            # server 已退出或管道已关闭 → 视为连接断开
            raise MCPConnectionError(f"Failed to write to MCP server: {e}") from e

    def request(self, method: str, params: Optional[Dict] = None) -> Any:
        """发送 JSON-RPC 请求并同步等待匹配 id 的响应

        参数:
            method: MCP 方法名(如 "tools/list")
            params: 方法参数

        返回:
            Any: 响应的 result 字段

        异常:
            MCPConnectionError: 未连接 / server 已退出 / 等待超时
            MCPProtocolError: server 返回 JSON-RPC error 响应
        """
        if self._closed or self._proc is None:
            raise MCPConnectionError("MCP session is not connected")

        request_id = self._new_id()
        payload: Dict[str, Any] = {
            "jsonrpc": JSONRPC_VERSION,
            "id": request_id,
            "method": method,
        }
        if params is not None:
            payload["params"] = params
        self._write(payload)

        # 在超时窗口内轮询 inbox, 找到自己 id 的响应
        # (期间到达的其他消息——通知、其他请求的响应——直接丢弃)
        deadline = time.monotonic() + self._timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                msg = self._inbox.get(timeout=remaining)
            except queue.Empty:
                break

            if msg.get("id") != request_id:
                continue
            if "error" in msg:
                err = msg["error"]
                raise MCPProtocolError(
                    err.get("message", "unknown error"), err.get("code")
                )
            return msg.get("result")

        raise MCPConnectionError(
            f"Timeout ({self._timeout}s) waiting for response to '{method}'"
        )

    def notify(self, method: str, params: Optional[Dict] = None) -> None:
        """发送 JSON-RPC 通知(无 id, server 不响应)

        用于 initialized 等单向通知消息。
        """
        payload: Dict[str, Any] = {
            "jsonrpc": JSONRPC_VERSION,
            "method": method,
        }
        if params is not None:
            payload["params"] = params
        self._write(payload)

    # === 关闭 ===

    def close(self) -> None:
        """终止 server 子进程并释放资源(幂等, 可多次调用)"""
        if self._closed:
            return
        self._closed = True

        if self._proc is not None:
            try:
                self._proc.terminate()          # Windows: TerminateProcess
                self._proc.wait(timeout=3)
            except (subprocess.TimeoutExpired, OSError):
                try:
                    self._proc.kill()
                except OSError:
                    pass
            # 关闭管道 → reader 线程 readline 返回 EOF 自然退出
            for stream in (self._proc.stdout, self._proc.stdin, self._proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
            self._proc = None
