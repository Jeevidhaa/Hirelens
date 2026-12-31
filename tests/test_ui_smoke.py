"""Run every page headlessly with Streamlit's AppTest and fail on any exception."""
import importlib
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")
PAGES = ["overview", "jobs", "candidates", "screening", "matching", "interviews", "reports", "agents", "settings"]


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("RECRUIT_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RECRUIT_DB_PATH", str(tmp_path / "ui.db"))
    monkeypatch.setenv("RECRUIT_UPLOAD_DIR", str(tmp_path / "up"))
    monkeypatch.setenv("HIRELENS_GATEWAY", "local")
    import config
    importlib.reload(config)
    import ui.state
    ui.state.get_orch.clear()
    return tmp_path


def _open(page, monkeypatch=None):
    import os
    os.environ["HIRELENS_START_PAGE"] = page
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    return at


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_with_no_data(env, page):
    at = _open(page)
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_with_generated_data(env, page):
    from orchestrator import RecruitmentOrchestrator
    from services import demo
    demo.load_demo(RecruitmentOrchestrator(gateway="local"), n=6, seed=3)
    at = _open(page)
    assert not at.exception, [e.value for e in at.exception]


def test_detail_panels_render_for_a_selected_candidate_and_job(env):
    from orchestrator import RecruitmentOrchestrator
    from services import demo
    o = RecruitmentOrchestrator(gateway="local")
    demo.load_demo(o, n=6, seed=4)
    cid = o.repo.list_candidates()[0]["id"]
    jid = o.repo.list_jobs()[0]["id"]
    import os
    os.environ["HIRELENS_START_PAGE"] = "candidates"
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["selected_candidate_id"] = cid
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) >= 5
    os.environ["HIRELENS_START_PAGE"] = "jobs"
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["selected_job_id"] = jid
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Applicants" in m.value for m in at.markdown)


def test_matching_page_shows_breakdown_for_chosen_job(env):
    from orchestrator import RecruitmentOrchestrator
    from services import demo
    o = RecruitmentOrchestrator(gateway="local")
    demo.load_demo(o, n=6, seed=4)
    import os
    os.environ["HIRELENS_START_PAGE"] = "matching"
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["matching_job_id"] = o.repo.list_jobs()[0]["id"]
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Overall match" in m.label for m in at.metric)


def test_shortlist_button_and_reason_rule_through_the_ui(env):
    from orchestrator import RecruitmentOrchestrator
    from services import demo
    o = RecruitmentOrchestrator(gateway="local")
    demo.load_demo(o, n=4, seed=4)
    import os
    os.environ["HIRELENS_START_PAGE"] = "matching"
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["matching_job_id"] = o.repo.list_jobs()[0]["id"]
    at.run()
    # the full decision form refuses an empty reason
    next(b for b in at.button if "Apply status change" in b.label).click()
    at.run()
    assert any("reason is required" in e.value for e in at.error)
    # the visible Shortlist button works and is recorded with its reason
    next(b for b in at.button if b.label == "Shortlist").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    shortlisted = [a for a in o.repo.list_applications() if a["status"] == "shortlisted"]
    assert len(shortlisted) == 1
    hist = o.repo.status_history(shortlisted[0]["id"])
    assert hist[0]["actor"] == "recruiter" and "Shortlisted" in hist[0]["reason"]


def test_dates_are_shown_day_month_year():
    from ui import components as ui
    assert ui.fmt_date("2026-11-06T10:30:00") == "06/11/2026"
    assert ui.fmt_dt("2026-11-06T10:30:00") == "06/11/2026, 10:30"


def test_schedule_dialog_uses_a_plain_text_field_for_the_interviewer(env):
    """The old dropdown with typed-in options lost the typed name. A plain text field keeps it.
    (Streamlit's test runner cannot click inside dialogs, so this checks the field type; booking logic is tested elsewhere.)"""
    from orchestrator import RecruitmentOrchestrator
    from services import demo
    o = RecruitmentOrchestrator(gateway="local")
    demo.load_demo(o, n=4, seed=4)
    o.change_status(o.repo.list_applications()[0]["id"], "shortlisted", "Meets the required skills")
    import os
    os.environ["HIRELENS_START_PAGE"] = "interviews"
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    next(b for b in at.button if b.label == "Schedule interview").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Interviewer name" in t.label for t in at.text_input)
    assert not any("Interviewer" in sb.label for sb in at.selectbox)
