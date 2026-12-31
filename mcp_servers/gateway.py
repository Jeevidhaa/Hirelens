"""Tool gateway used by the agents.

McpGateway talks to the three MCP servers over the real MCP protocol (stdio subprocesses).
LocalGateway calls the very same tool functions in-process. It is used for fast tests and as an
automatic fallback if the MCP package cannot start; the app always shows which mode is active.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path

from mcp_servers.tool_impl import TOOLS

ROOT = Path(__file__).resolve().parents[1]
SERVER_FILES = {
    "resume_parser": "resume_parser_server.py",
    "ats": "ats_server.py",
    "calendar": "calendar_server.py",
}
CALL_TIMEOUT = 90


class ToolError(RuntimeError):
    pass


class LocalGateway:
    mode = "direct"

    def __init__(self, repo):
        self.repo = repo
        self.calls = 0

    def call(self, server: str, tool: str, **args) -> dict:
        self.calls += 1
        return json.loads(json.dumps(TOOLS[server][tool](self.repo, **args), default=str))

    def describe(self) -> dict:
        return {"mode": "direct", "servers": {s: sorted(t) for s, t in TOOLS.items()}, "calls": self.calls,
                "note": "MCP servers are not running; the same tool functions are called in-process."}

    def close(self) -> None:
        pass


class McpGateway:
    mode = "mcp"

    def __init__(self, db_path):
        from mcp import ClientSession  # noqa: F401  (fail fast if the SDK is missing)
        self.db_path = str(db_path)
        self.calls = 0
        self._queues: dict[str, asyncio.Queue] = {}
        self._tasks: dict[str, asyncio.Task] = {}
        self._ready: dict[str, asyncio.Future] = {}
        self._tools: dict[str, list[str]] = {}
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, name="mcp-loop", daemon=True)
        self._thread.start()

    # ---- background loop side
    async def _serve(self, name: str) -> None:
        from mcp import ClientSession
        from mcp.client.stdio import StdioServerParameters, stdio_client

        params = StdioServerParameters(
            command=sys.executable, args=[str(ROOT / "mcp_servers" / SERVER_FILES[name])], cwd=str(ROOT),
            env={"RECRUIT_DB_PATH": self.db_path, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"})
        queue = self._queues[name]
        try:
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    self._tools[name] = sorted(t.name for t in listed.tools)
                    if not self._ready[name].done():
                        self._ready[name].set_result(True)
                    while True:
                        item = await queue.get()
                        if item is None:
                            return
                        tool, args, fut = item
                        try:
                            fut.set_result(await session.call_tool(tool, args))
                        except Exception as exc:  # report to the caller, keep serving
                            fut.set_exception(exc)
        except Exception as exc:
            if not self._ready[name].done():
                self._ready[name].set_exception(exc)
        finally:
            self._tasks.pop(name, None)

    async def _request(self, name: str, tool: str, args: dict):
        if name not in self._tasks:
            self._queues[name] = asyncio.Queue()
            self._ready[name] = self._loop.create_future()
            self._tasks[name] = self._loop.create_task(self._serve(name))
        await asyncio.wait_for(asyncio.shield(self._ready[name]), timeout=40)
        fut = self._loop.create_future()
        await self._queues[name].put((tool, args, fut))
        return await fut

    async def _start(self, name: str):
        if name not in self._tasks:
            self._queues[name] = asyncio.Queue()
            self._ready[name] = self._loop.create_future()
            self._tasks[name] = self._loop.create_task(self._serve(name))
        await asyncio.wait_for(asyncio.shield(self._ready[name]), timeout=40)

    # ---- synchronous API
    def start_all(self) -> None:
        """Start all three servers in parallel. Raises if any fails."""
        async def go():
            await asyncio.gather(*[self._start(n) for n in SERVER_FILES])
        asyncio.run_coroutine_threadsafe(go(), self._loop).result(timeout=60)

    def call(self, server: str, tool: str, **args) -> dict:
        self.calls += 1
        try:
            res = asyncio.run_coroutine_threadsafe(self._request(server, tool, args), self._loop).result(timeout=CALL_TIMEOUT)
        except FutureTimeout as exc:
            raise ToolError(f"MCP call {server}.{tool} timed out") from exc
        text = res.content[0].text if res.content else "{}"
        if getattr(res, "is_error", False) or getattr(res, "isError", False):
            raise ToolError(f"MCP tool {server}.{tool} failed: {text[:300]}")
        return json.loads(text)

    def describe(self) -> dict:
        return {"mode": "mcp", "servers": dict(self._tools), "calls": self.calls,
                "note": "Three MCP servers run as separate processes and talk to the agents over the MCP protocol (stdio)."}

    def close(self) -> None:
        async def stop():
            for q in self._queues.values():
                await q.put(None)
        try:
            asyncio.run_coroutine_threadsafe(stop(), self._loop).result(timeout=10)
        except Exception:
            pass
        self._loop.call_soon_threadsafe(self._loop.stop)


def make_gateway(repo, preference: str = "auto"):
    """preference: 'mcp' (raise on failure), 'local', or 'auto' (MCP, falling back to local)."""
    if preference == "local" or (preference == "auto" and os.getenv("HIRELENS_GATEWAY") == "local"):
        return LocalGateway(repo), ""
    try:
        gw = McpGateway(repo.db_path)
        gw.start_all()
        return gw, ""
    except Exception as exc:
        if preference == "mcp":
            raise
        return LocalGateway(repo), f"MCP could not start ({type(exc).__name__}: {str(exc)[:120]}). Using direct mode."
