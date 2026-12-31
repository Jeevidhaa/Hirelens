import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from orchestrator import RecruitmentOrchestrator  # noqa: E402


@pytest.fixture()
def orch(tmp_path):
    """Fast in-process tool calls. MCP over real subprocesses is covered in test_mcp.py."""
    o = RecruitmentOrchestrator(db_path=tmp_path / "t.db", upload_dir=tmp_path / "uploads", gateway="local")
    yield o
    o.close()
