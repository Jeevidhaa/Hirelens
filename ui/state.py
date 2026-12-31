"""Shared access to the orchestrator. Streamlit session state holds only temporary UI state."""
from __future__ import annotations

import streamlit as st

from orchestrator import RecruitmentOrchestrator


@st.cache_resource(show_spinner=False)
def get_orch() -> RecruitmentOrchestrator:
    return RecruitmentOrchestrator()
