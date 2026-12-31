from datetime import date

import pandas as pd

from orchestrator import RecruitmentOrchestrator
from services import demo, reports
from tests.helpers import ingest, make_job

TODAY = date(2026, 11, 4)


def test_data_survives_restart(orch, tmp_path):
    job = make_job(orch)
    docs = demo.make_documents(3, seed=21, today=TODAY)
    for fname, data, _t, _ in docs:
        ingest(orch, fname, data, [job])
    again = RecruitmentOrchestrator(db_path=orch.db_path, upload_dir=tmp_path / "uploads", gateway="local")
    assert len(again.repo.list_candidates()) == 3
    assert again.repo.get_job(job)["title"] == "Backend Engineer"
    assert len(again.repo.list_applications(job_id=job)) == 3
    assert again.repo.counts()["candidates"] == 3


def test_job_validation_reports_each_problem(orch):
    jid, errs = orch.create_job({"title": "", "description": "short", "required_skills": "", "department": "", "location": ""})
    assert jid is None and len(errs) >= 4


def test_duplicate_application_and_duplicate_email_are_prevented(orch):
    job = make_job(orch)
    fname, data, truth, _ = demo.make_documents(1, seed=3, today=TODAY)[0]
    first = ingest(orch, fname, data, [job])
    second = ingest(orch, fname, data, [job])
    assert second["candidate_id"] == first["candidate_id"] and second["created"] is False
    assert any("already" in n for n in second["notes"])
    assert len(orch.repo.list_candidates()) == 1
    assert len(orch.repo.list_applications(job_id=job)) == 1
    _, errs = orch.apply_to_job(first["candidate_id"], job)
    assert errs


def test_one_bad_file_does_not_stop_the_batch(orch):
    good = demo.make_documents(2, seed=4, today=TODAY)
    batch = [good[0][:2], ("broken.pdf", b"%PDF-1.4 junk"), ("notes.exe", b"MZ"), good[1][:2]]
    statuses = [orch.screen_file(n, d)["status"] for n, d in batch]
    assert statuses == ["review_required", "failed", "failed", "review_required"]


def test_status_change_needs_a_reason_and_is_recorded(orch):
    job = make_job(orch)
    fname, data, _t, _ = demo.make_documents(1, seed=8)[0]
    app = ingest(orch, fname, data, [job])["applications"][0]
    assert orch.change_status(app, "shortlisted", "  ")
    assert orch.change_status(app, "shortlisted", "Meets every required skill") == []
    assert orch.repo.get_application(app)["status"] == "shortlisted"
    hist = orch.repo.status_history(app)
    assert hist[0]["to_status"] == "shortlisted" and hist[0]["reason"] == "Meets every required skill" and hist[0]["actor"] == "recruiter"


def test_nothing_is_auto_rejected(orch):
    job = make_job(orch, required_skills=["Kubernetes", "Terraform", "Ansible"], min_experience=10)
    for fname, data, _t, _ in demo.make_documents(6, seed=9, today=TODAY):
        ingest(orch, fname, data, [job])
    statuses = {a["status"] for a in orch.repo.list_applications(job_id=job)}
    assert "not_progressed" not in statuses and statuses <= {"under_review", "new"}


def test_ranking_is_sorted_and_explained(orch):
    job = make_job(orch)
    for fname, data, _t, _ in demo.make_documents(9, seed=31, today=TODAY):
        ingest(orch, fname, data, [job])
    rows = orch.rank_job(job)
    totals = [r["total"] for r in rows]
    assert totals == sorted(totals, reverse=True)
    assert [r["rank"] for r in rows] == list(range(1, len(rows) + 1))
    assert all(r["rationale"] for r in rows)


def test_editing_a_job_recomputes_scores(orch):
    job = make_job(orch)
    fname, data, _t, _ = demo.make_documents(1, seed=12)[0]
    app = ingest(orch, fname, data, [job])["applications"][0]
    before = orch.repo.get_match(app)["required_coverage"]
    form = {"title": "Backend Engineer", "department": "Engineering", "location": "Remote",
            "description": "Build services and APIs for the platform with solid testing habits.",
            "required_skills": ["Quantum Basketweaving"], "preferred_skills": [], "min_experience": 0}
    assert orch.update_job(job, form) == []
    assert orch.repo.get_match(app)["required_coverage"] == 0.0


def test_report_numbers_match_the_database_and_csv_round_trips(orch, tmp_path):
    job = make_job(orch)
    for fname, data, _t, _ in demo.make_documents(5, seed=41, today=TODAY):
        ingest(orch, fname, data, [job])
    apps = orch.repo.list_applications(job_id=job)
    orch.change_status(apps[0]["id"], "shortlisted", "Good fit on skills")
    df = reports.build_report(orch.repo, job_id=job)
    assert len(df) == len(apps) == 5
    assert (df["Application status"] == "Shortlisted").sum() == 1
    out = tmp_path / "r.csv"
    out.write_bytes(reports.to_csv(df))
    back = pd.read_csv(out, encoding="utf-8-sig")
    assert list(back.columns) == list(df.columns) and len(back) == 5
    summary = reports.job_summary(df)
    assert int(summary.loc[0, "Applications"]) == 5 and int(summary.loc[0, "Shortlisted or later"]) == 1


def test_demo_data_is_labelled_and_removable(orch):
    out = demo.load_demo(orch, n=6, seed=2)
    assert out["jobs"] == 3 and out["candidates"] == 6
    df = reports.build_report(orch.repo)
    assert set(df["Data source"]) == {"Demo (synthetic)"}
    assert reports.build_report(orch.repo, include_demo=False).empty
    gone = orch.delete_demo_data()
    assert gone["candidates"] == 6 and gone["jobs"] == 3
    assert orch.repo.counts()["candidates"] == 0 and not list(orch.upload_dir.iterdir())


def test_job_shows_its_applicants_after_resumes_are_saved_against_it(orch):
    job = make_job(orch)
    for fname, data, _t, _ in demo.make_documents(2, seed=61, today=TODAY):
        ingest(orch, fname, data, [job])
    listed = next(j for j in orch.repo.list_jobs() if j["id"] == job)
    assert listed["application_count"] == 2


def test_rescan_fills_work_history_for_an_already_saved_candidate(orch):
    job = make_job(orch)
    text = ("Asha Rao\nasha@example.com\n+91 98765 43210\n\nSKILLS\nPython, SQL\n\nINTERNSHIPS\n"
            "Software Engineer Intern | HCL Technologies | Apr 2026 - Jul 2026\n\nEDUCATION\nB.Tech Computer Science\n" + "Python developer. " * 5)
    data = text.encode()
    draft = orch.screen_file("asha.txt", data)
    res = orch.save_screened(draft, {**draft["profile"], "experience_entries": ""}, data, [job])  # recruiter saved without them
    cid = res["candidate_id"]
    assert orch.repo.get_candidate(cid)["organizations"] == []
    out = orch.rescan_candidate(cid)
    assert out["ok"] and orch.repo.get_candidate(cid)["organizations"] == ["HCL Technologies"]
