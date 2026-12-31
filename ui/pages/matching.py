"""Matching and Rankings: pick a job, see an explained ranking, inspect evidence, change status with a reason."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import config
from services import ai, retrieval
from ui import components as ui
from ui.nav import PAGES
from ui.state import get_orch


def render() -> None:
    o = get_orch()
    ui.page_header("Hiring", "Matching and Rankings", "Compare candidates against one job. Scores are explained and never reject anyone.", banner_key="matching")
    jobs = o.repo.list_jobs()
    if not jobs:
        ui.empty_state("No jobs yet", "Create a job first, then apply candidates to it.")
        ui.footer()
        return
    ids = [j["id"] for j in jobs]
    labels = {j["id"]: f"{j['title']} ({j['status']})" for j in jobs}
    preset = st.session_state.pop("matching_job_id", None)
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    job_id = c1.selectbox("Job", ids, index=ids.index(preset) if preset in ids else None, format_func=labels.get,
                          placeholder="Select a job to see rankings", key="matching_job")
    if not job_id:
        st.info("Choose a job to see its ranking. Candidates are only ever compared with the job you select.")
        ui.footer()
        return
    if c2.button("Recalculate scores", icon=":material/refresh:", width="stretch"):
        o.rank_job(job_id, recompute=True)
        st.toast("Scores recalculated")
    job = o.repo.get_job(job_id)
    rows = o.rank_job(job_id)
    if not rows:
        ui.empty_state("No applicants for this job", "Upload resumes on the Resume Screening page and apply them to this job.")
        ui.footer()
        return

    df = pd.DataFrame([{
        "Rank": r["rank"], "Candidate": r["candidate_name"], "Overall match": ui.pct(r["total"]),
        "Required skills": ui.pct(r["required_coverage"]), "Experience": ui.pct(r["experience_score"]),
        "Review": "Review needed" if r["review_needed"] else "Ready", "Status": config.STATUS_LABEL[r["status"]],
        "Why": r["rationale"],
    } for r in rows])
    sel = ui.df_view(df, "rank_table", height=min(120 + 35 * len(rows), 420))
    row = rows[sel] if sel is not None else rows[0]
    if sel is None:
        st.caption("Showing the top-ranked candidate. Select another row to change.")

    result = o.repo.get_match(row["application_id"])
    ui.section(f"{row['candidate_name']} for {job['title']}")
    app_now = o.repo.get_application(row["application_id"])
    q0, q1, q2, q3 = st.columns([1, 3, 1.2, 1.6], vertical_alignment="bottom")
    with q0:
        st.markdown("Status")
        ui.status_badge(app_now["status"])
    quick_reason = q1.text_input("Reason (recorded with the change)", value="Shortlisted after reviewing score and evidence",
                                 key=f"qr_{row['application_id']}")
    can_shortlist = app_now["status"] in ("new", "under_review")
    if q2.button("Shortlist", type="primary", disabled=not can_shortlist, icon=":material/check_circle:", width="stretch",
                 help="Approves this candidate for interviews. Recorded with your reason."):
        errs = o.change_status(row["application_id"], "shortlisted", quick_reason)
        st.error(errs[0]) if errs else st.rerun()
    if app_now["status"] == "shortlisted":
        q3.page_link(PAGES["interviews"], label="Schedule interview", icon=":material/event:")
    t1, t2, t3 = st.tabs(["Score breakdown", "Resume evidence", "Decision"])
    with t1:
        ui.render_match(result)
    with t2:
        reqs = job["required_skills"] + job["preferred_skills"]
        ev = retrieval.evidence_for_requirements(o.repo, row["candidate_id"], reqs, index=o.index)
        st.caption(f"Snippets are quoted from this candidate's resume only. Method: {o.index.label}.")
        collected = []
        for req in reqs:
            hits = ev.get(req, [])
            with st.expander(f"{req}  ,  {len(hits)} snippet(s)" if hits else f"{req}  ,  no supporting text found"):
                if not hits:
                    st.caption("No text in the resume mentions this requirement.")
                for h in hits:
                    st.markdown(ui.snippet_html(h), unsafe_allow_html=True)
                    collected.append(h)
        if ai.is_configured() and st.button("Explain with Gemini (retrieved snippets only)", icon=":material/auto_awesome:"):
            ok, text = ai.explain_with_evidence(job["title"], reqs, collected[:12])
            if ok:
                st.markdown(f'<div class="hl-ai"><b>AI explanation</b>, generated only from the snippets above<br>{text}</div>', unsafe_allow_html=True)
            else:
                st.warning(text)
    with t3:
        app = o.repo.get_application(row["application_id"])
        st.markdown("Current status")
        ui.status_badge(app["status"])
        st.caption("The recruiter decides. Every change needs a reason and is recorded.")
        with st.form(f"decision_{row['application_id']}", border=False):
            keys = [k for k, _ in config.PIPELINE_STATUSES if k != app["status"]]
            new = st.selectbox("Move to", keys, index=keys.index("shortlisted") if "shortlisted" in keys else 0,
                               format_func=config.STATUS_LABEL.get)
            reason = st.text_input("Reason (required)", placeholder="e.g. Covers all required skills with project evidence")
            if st.form_submit_button("Apply status change", type="primary"):
                errs = o.change_status(row["application_id"], new, reason)
                if errs:
                    st.error(errs[0])
                else:
                    st.success(f"Moved to {config.STATUS_LABEL[new]}.")
                    st.rerun()
        hist = o.repo.status_history(row["application_id"])
        st.markdown("**History**")
        st.dataframe(pd.DataFrame([{"When": ui.fmt_dt(h["created_at"]), "From": config.STATUS_LABEL.get(h["from_status"], "-"),
                                    "To": config.STATUS_LABEL.get(h["to_status"], h["to_status"]), "By": h["actor"],
                                    "Reason": h["reason"]} for h in hist]), hide_index=True, width="stretch")
    ui.footer()
