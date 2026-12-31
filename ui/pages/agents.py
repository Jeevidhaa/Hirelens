"""Agent Activity: agent cards, MCP servers and tools, search index status, and the A2A message log."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import components as ui
from ui.state import get_orch


def render() -> None:
    o = get_orch()
    ui.page_header("Insights", "Agent Activity", "How the agents, MCP servers and search index work together.", banner_key="agents")

    ui.section("Agents (A2A cards)")
    st.dataframe(pd.DataFrame([{"Agent": c.title, "Does": c.description, "Accepts messages": ", ".join(c.accepts) or "none (starts the chain)",
                                "Uses tools": ", ".join(c.tools)} for c in o.bus.cards()]), hide_index=True, width="stretch")

    ui.section("MCP servers")
    g = o.gateway.describe()
    if g["mode"] == "mcp":
        st.success(f"MCP mode: {len(g['servers'])} servers running as separate processes. {g['calls']} tool calls made in this session.")
    else:
        st.warning(f"Direct mode. {o.gateway_note or g['note']}")
    st.dataframe(pd.DataFrame([{"Server": name.replace("_", " ").title(), "Tools": ", ".join(tools)} for name, tools in g["servers"].items()]),
                 hide_index=True, width="stretch")

    ui.section("Search index (RAG)")
    st.markdown(f"**Method:** {o.index.label}")
    if o.index.active:
        st.caption(f"{o.index.count()} chunks are stored in ChromaDB with candidate, resume, section, page and chunk metadata. "
                   "Every query is filtered to one candidate before ranking.")
    else:
        st.caption("Keyword search over the same stored chunks is being used. Install requirements-rag.txt to turn on vector search.")

    ui.section("Message log")
    msgs = o.repo.recent_agent_messages(200)
    if not msgs:
        st.caption("No messages yet. Save a resume against a job and the chain Screening, Matching, Ranking will appear here.")
    else:
        names = {"resume_screening": "Resume Screening", "job_matching": "Job Matching", "candidate_ranking": "Candidate Ranking",
                 "interview_coordination": "Interview Coordination", "orchestrator": "Recruiter action"}
        st.dataframe(pd.DataFrame([{"When": ui.fmt_dt(m["created_at"]), "From": names.get(m["sender"], m["sender"]),
                                    "To": names.get(m["receiver"], m["receiver"]), "Message": m["kind"].replace("_", " "),
                                    "Result": m["result_summary"], "Status": m["status"], "Task": m["task_id"]} for m in msgs]),
                     hide_index=True, width="stretch", height=380)
    ui.footer()
