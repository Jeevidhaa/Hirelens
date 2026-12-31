"""Real MCP protocol tests: the servers run as subprocesses and the agents talk to them over stdio."""
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("mcp")

from mcp_servers.gateway import McpGateway  # noqa: E402
from orchestrator import RecruitmentOrchestrator  # noqa: E402
from services import demo  # noqa: E402
from tests.helpers import make_job  # noqa: E402

TODAY = date(2026, 11, 4)


@pytest.fixture(scope="module")
def mcp_orch(tmp_path_factory):
    base = tmp_path_factory.mktemp("mcp")
    o = RecruitmentOrchestrator(db_path=base / "m.db", upload_dir=base / "up", gateway="mcp")
    yield o
    o.close()


def test_three_servers_are_running_and_list_their_tools(mcp_orch):
    d = mcp_orch.gateway.describe()
    assert d["mode"] == "mcp"
    assert set(d["servers"]) == {"resume_parser", "ats", "calendar"}
    assert {"extract_resume_text", "parse_resume_text"} <= set(d["servers"]["resume_parser"])
    assert {"get_job", "create_application", "update_application_status", "save_match_result"} <= set(d["servers"]["ats"])
    assert {"book_interview", "check_availability", "suggest_slots", "cancel_interview"} <= set(d["servers"]["calendar"])


def test_parser_server_matches_in_process_parser(mcp_orch):
    from agents.resume_screening_agent import ResumeScreeningAgent
    fname, data, truth, _ = demo.make_documents(1, seed=14, today=TODAY)[0]
    via_mcp = mcp_orch.screen_file(fname, data)
    assert via_mcp["status"] == "review_required"
    assert via_mcp["profile"]["email"] == truth.email
    from services import parsing, extraction
    local = parsing.parse_resume(extraction.extract(fname, data).text)
    assert via_mcp["profile"]["skills"] == local["skills"]


def test_full_flow_over_mcp_including_calendar_overlap_refusal(mcp_orch):
    o = mcp_orch
    job = make_job(o)
    ids = []
    for fname, data, _t, _ in demo.make_documents(2, seed=15, today=TODAY):
        draft = o.screen_file(fname, data)
        res = o.save_screened(draft, draft["profile"], data, [job])
        assert res["ok"], res
        ids.append(res["applications"][0])
    assert [r["rank"] for r in o.rank_job(job)] == [1, 2]
    for a in ids:
        assert o.change_status(a, "shortlisted", "Meets the required skills") == []
    start = datetime(2027, 1, 12, 10, 0)
    first, errs = o.interviews.schedule(ids[0], "Meera Iyer", start, 60, "Video")
    assert first and not errs
    iid, errs = o.interviews.schedule(ids[1], "Meera Iyer", start + timedelta(minutes=30), 60, "Video")
    assert iid is None and "already has an interview" in errs[0]       # refused by the Calendar MCP server
    ok, errs = o.interviews.schedule(ids[1], "Meera Iyer", start + timedelta(minutes=60), 60, "Video")
    assert ok and not errs
    assert o.gateway.calls > 20


def test_a2a_messages_follow_the_documented_chain(mcp_orch):
    kinds = [(m["sender"], m["receiver"], m["kind"]) for m in mcp_orch.repo.recent_agent_messages(100)]
    assert ("resume_screening", "job_matching", "shortlisted_profile") in kinds
    assert any(k[:2] == ("job_matching", "candidate_ranking") for k in kinds)
    assert ("orchestrator", "interview_coordination", "shortlist_approved") in kinds


def test_calendar_tool_can_be_called_directly(mcp_orch):
    free = mcp_orch.gateway.call("calendar", "suggest_slots", interviewer="Nobody New", day_iso="2027-02-01T00:00:00", duration_minutes=60)
    assert free["ok"] and free["slots"][0].endswith("09:00:00")
