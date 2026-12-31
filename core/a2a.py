"""Agent-to-agent messaging in the spirit of Google's A2A: agent cards, tasks, messages and results.

This is an in-process implementation of the concepts (discovery by card, a task id that links a
conversation, a typed message, a result), not the HTTP wire protocol. Every message is stored so the
recruiter can inspect exactly what one agent told another.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass
class AgentCard:
    name: str
    title: str
    description: str
    accepts: list[str] = field(default_factory=list)  # message kinds this agent handles
    tools: list[str] = field(default_factory=list)    # MCP tools it uses


class A2ABus:
    def __init__(self, repo):
        self.repo = repo
        self.agents: dict = {}

    def register(self, agent) -> None:
        self.agents[agent.card.name] = agent

    def cards(self) -> list[AgentCard]:
        return [a.card for a in self.agents.values()]

    def send(self, sender: str, receiver: str, kind: str, payload: dict, task_id: str | None = None) -> dict:
        """Deliver a message and return the receiver's result. The exchange is logged either way."""
        task_id = task_id or uuid.uuid4().hex[:10]
        agent = self.agents.get(receiver)
        if agent is None or kind not in agent.card.accepts:
            self.repo.log_agent_message(task_id, sender, receiver, kind, payload, "Receiver does not accept this message", "rejected")
            return {"ok": False, "error": f"{receiver} does not accept '{kind}'"}
        try:
            result = agent.handle(kind, payload, task_id) or {}
            self.repo.log_agent_message(task_id, sender, receiver, kind, payload, result.get("summary", "done"), "completed")
            return {"ok": True, "task_id": task_id, **result}
        except Exception as exc:  # a failing agent must not take the whole request down silently
            self.repo.log_agent_message(task_id, sender, receiver, kind, payload, f"Failed: {type(exc).__name__}", "failed")
            raise
