"""Shared helpers for the MCP server processes."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:  # mcp 2.x
    from mcp.server.mcpserver import MCPServer
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore

from database.repository import Repository  # noqa: E402


def make_server(name: str, instructions: str):
    return MCPServer(name, instructions=instructions)


def repo() -> Repository:
    return Repository(os.environ.get("RECRUIT_DB_PATH", str(ROOT / "data" / "recruitment.db")))


def out(result: dict) -> str:
    return json.dumps(result, default=str)
