"""Shared test helpers."""
def make_job(orch, **over):
    form = {
        "title": "Backend Engineer", "department": "Engineering", "location": "Remote",
        "description": "Build services and APIs for the platform with solid testing habits.",
        "required_skills": ["Python", "SQL", "Docker"], "preferred_skills": ["Git"], "min_experience": 2,
    }
    form.update(over)
    jid, errs = orch.create_job(form)
    assert not errs, errs
    return jid


def ingest(orch, fname, data, job_ids, **profile_over):
    draft = orch.screen_file(fname, data)
    assert draft["status"] == "review_required", draft["error"]
    profile = {**draft["profile"], **profile_over}
    res = orch.save_screened(draft, profile, data, job_ids)
    assert res["ok"], res["errors"]
    return res
