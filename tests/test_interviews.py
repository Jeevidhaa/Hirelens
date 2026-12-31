import random
from datetime import datetime, timedelta

from services import demo, interviews as rules
from tests.helpers import ingest, make_job

BASE = datetime(2026, 12, 1, 9, 0)


def test_overlap_rule_matches_a_brute_force_oracle():
    """Compare the interval rule with a minute-by-minute simulation on random cases."""
    rng = random.Random(1)
    for _ in range(500):
        a_start = BASE + timedelta(minutes=rng.randrange(0, 300, 5))
        b_start = BASE + timedelta(minutes=rng.randrange(0, 300, 5))
        a_len, b_len = rng.choice([15, 30, 45, 60, 90]), rng.choice([15, 30, 45, 60, 90])
        minutes_a = {a_start + timedelta(minutes=m) for m in range(a_len)}
        minutes_b = {b_start + timedelta(minutes=m) for m in range(b_len)}
        assert rules.overlaps(a_start, a_len, b_start, b_len) == bool(minutes_a & minutes_b)


def test_back_to_back_is_allowed():
    assert not rules.overlaps(BASE, 60, BASE + timedelta(minutes=60), 30)


def test_suggested_slots_never_conflict():
    existing = [{"id": "x", "status": "scheduled", "start_time": BASE.replace(hour=10).isoformat(), "duration_minutes": 60}]
    slots = rules.suggest_slots(existing, BASE, 60, limit=20)
    assert slots and all(not rules.find_conflicts(existing, s, 60) for s in slots)
    assert BASE.replace(hour=10) not in slots and BASE.replace(hour=9, minute=30) not in slots


def _shortlisted_pair(orch):
    job = make_job(orch)
    apps = []
    for fname, data, _t, _ in demo.make_documents(2, seed=5, today=datetime(2026, 11, 4).date()):
        res = ingest(orch, fname, data, [job])
        app_id = res["applications"][0]
        assert orch.change_status(app_id, "shortlisted", "Strong match on required skills") == []
        apps.append(app_id)
    return apps


def test_interview_needs_recruiter_shortlist_first(orch):
    job = make_job(orch)
    fname, data, _t, _ = demo.make_documents(1, seed=5)[0]
    app_id = ingest(orch, fname, data, [job])["applications"][0]
    iid, errs = orch.interviews.schedule(app_id, "Meera", BASE, 60, "Video")
    assert iid is None and "Shortlist" in errs[0]


def test_overlapping_interviewer_booking_is_blocked_and_adjacent_is_allowed(orch):
    a, b = _shortlisted_pair(orch)
    first, errs = orch.interviews.schedule(a, "Meera Iyer", BASE, 60, "Video")
    assert first and not errs
    iid, errs = orch.interviews.schedule(b, "meera iyer", BASE + timedelta(minutes=30), 60, "Video")
    assert iid is None and "already has an interview" in errs[0]
    iid, errs = orch.interviews.schedule(b, "Meera Iyer", BASE + timedelta(minutes=60), 60, "Video")
    assert iid and not errs


def test_reschedule_ignores_itself_and_cancel_frees_the_slot(orch):
    a, b = _shortlisted_pair(orch)
    i1, _ = orch.interviews.schedule(a, "Ravi", BASE, 60, "Video")
    assert orch.interviews.reschedule(i1, "Ravi", BASE + timedelta(minutes=15), 60, "Video") == []
    assert orch.interviews.schedule(b, "Ravi", BASE + timedelta(minutes=30), 30, "Video")[0] is None
    assert orch.interviews.cancel(i1) == []
    assert orch.repo.get_application(a)["status"] == "shortlisted"
    assert orch.interviews.schedule(b, "Ravi", BASE + timedelta(minutes=30), 30, "Video")[0]


def test_feedback_persists_and_updates_status(orch, tmp_path):
    a, _ = _shortlisted_pair(orch)
    iid, _ = orch.interviews.schedule(a, "Ravi", BASE, 60, "Video")
    bad = orch.interviews.record_feedback(iid, {"technical": 9, "communication": 3, "problem_solving": 3,
                                                "culture_fit": 3, "recommendation": "Yes", "comments": "ok"})
    assert bad
    form = {"technical": 4, "communication": 5, "problem_solving": 3, "culture_fit": 4,
            "recommendation": "Yes", "comments": "Clear communicator, solid fundamentals."}
    assert orch.interviews.record_feedback(iid, form) == []
    assert orch.interviews.record_feedback(iid, form)  # second save is refused
    cand = orch.repo.get_application(a)["candidate_id"]
    fb = orch.repo.list_feedback(candidate_id=cand)
    assert len(fb) == 1 and fb[0]["technical"] == 4
    assert orch.repo.get_application(a)["status"] == "interviewed"
    # a fresh orchestrator on the same file still sees it
    from orchestrator import RecruitmentOrchestrator
    again = RecruitmentOrchestrator(db_path=orch.db_path, upload_dir=tmp_path / "uploads", gateway="local")
    assert len(again.repo.list_feedback(candidate_id=cand)) == 1


def test_feedback_is_not_part_of_the_pre_interview_score(orch):
    a, _ = _shortlisted_pair(orch)
    before = orch.matching.match_application(a)["total"]
    iid, _ = orch.interviews.schedule(a, "Ravi", BASE, 60, "Video")
    orch.interviews.record_feedback(iid, {"technical": 1, "communication": 1, "problem_solving": 1,
                                          "culture_fit": 1, "recommendation": "Strong no", "comments": "Struggled throughout."})
    assert orch.matching.match_application(a)["total"] == before
