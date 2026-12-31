"""Shared base for the four agents: a card for A2A discovery and helpers for MCP tool calls."""
from __future__ import annotations

import logging

from core.a2a import AgentCard


class BaseAgent:
    card: AgentCard

    def __init__(self, repo, gateway, bus):
        self.repo = repo
        self.gw = gateway
        self.bus = bus
        self.log = logging.getLogger(f"agents.{self.card.name}")
        bus.register(self)

    @property
    def name(self) -> str:
        return self.card.name

    def ats(self, tool: str, **args) -> dict:
        return self.gw.call("ats", tool, **args)

    def calendar(self, tool: str, **args) -> dict:
        return self.gw.call("calendar", tool, **args)

    def parser(self, tool: str, **args) -> dict:
        return self.gw.call("resume_parser", tool, **args)

    def handle(self, kind: str, payload: dict, task_id: str) -> dict:  # overridden by agents that accept messages
        return {"summary": "no handler"}
