"""Report building. Every figure comes from SQLite records."""
from __future__ import annotations

from datetime import date
from typing import Optional

import pandas as pd

import config

COLUMNS = [
    "Job", "Candidate", "Email", "Application status", "Applied on", "Overall match %",
    "Job fit %", "Required skill coverage %", "Experience alignment", "Profile completeness %",
    "Matched required skills", "Missing required skills", "Review needed", "Interviews held",
    "Average feedback (1-5)", "Latest recommendation", "Data source",
]


def _pct(v) -> Optional[float]:
    return None if v is None else round(v * 100, 1)


def build_report(repo, job_id: Optional[str] = None, statuses: Optional[list[str]] = None,
                 date_from: Optional[date] = None, date_to: Optional[date] = None,
                 include_demo: bool = True) -> pd.DataFrame:
    rows = []
    for app in repo.list_applications(job_id=job_id):
        if statuses and app["status"] not in statuses:
            continue
        applied = date.fromisoformat(app["created_at"][:10])
        if date_from and applied < date_from:
            continue
        if date_to and applied > date_to:
            continue
        demo = bool(app["candidate_demo"] or app["job_demo"])
        if demo and not include_demo:
            continue
        m = app["match_details"] or {}
        fb = [f for f in repo.list_feedback(candidate_id=app["candidate_id"]) if f["application_id"] == app["id"]]
        ivs = [i for i in repo.list_interviews(candidate_id=app["candidate_id"]) if i["application_id"] == app["id"]]
        scores = [(f["technical"] + f["communication"] + f["problem_solving"] + f["culture_fit"]) / 4 for f in fb]
        exp = m.get("experience", {})
        exp_text = "Unknown" if exp.get("score") is None and exp.get("required_years") else (
            "No minimum" if not exp.get("required_years") else f"{exp.get('candidate_years'):g} of {exp.get('required_years'):g} years")
        rows.append({
            "Job": app["job_title"], "Candidate": app["candidate_name"], "Email": app["candidate_email"] or "Unknown",
            "Application status": config.STATUS_LABEL.get(app["status"], app["status"]),
            "Applied on": applied.strftime("%d/%m/%Y"),
            "Overall match %": _pct(m.get("total")), "Job fit %": _pct(m.get("job_fit")),
            "Required skill coverage %": _pct(m.get("required_coverage")),
            "Experience alignment": exp_text if m else "Not scored",
            "Profile completeness %": _pct(m.get("completeness")),
            "Matched required skills": ", ".join(s["skill"] for s in m.get("required", {}).get("matched", [])),
            "Missing required skills": ", ".join(s["skill"] for s in m.get("required", {}).get("missing", [])),
            "Review needed": "Yes" if m.get("review_needed") else ("No" if m else "Not scored"),
            "Interviews held": sum(1 for i in ivs if i["status"] == "completed"),
            "Average feedback (1-5)": round(sum(scores) / len(scores), 2) if scores else None,
            "Latest recommendation": fb[0]["recommendation"] if fb else "",
            "Data source": "Demo (synthetic)" if demo else "Recruiter data",
        })
    df = pd.DataFrame(rows, columns=COLUMNS)
    if not df.empty:
        df = df.sort_values(["Job", "Overall match %"], ascending=[True, False], na_position="last").reset_index(drop=True)
    return df


def job_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["Job", "Applications", "Shortlisted or later", "Selected", "Average match %"])
    later = {"Shortlisted", "Interview scheduled", "Interviewed", "Selected"}
    g = df.groupby("Job")
    out = pd.DataFrame({
        "Applications": g.size(),
        "Shortlisted or later": g["Application status"].apply(lambda s: int(s.isin(later).sum())),
        "Selected": g["Application status"].apply(lambda s: int((s == "Selected").sum())),
        "Average match %": g["Overall match %"].mean().round(1),
    }).reset_index()
    return out


def to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")  # BOM so Excel on Windows opens it cleanly
