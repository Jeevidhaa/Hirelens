"""Jobs: searchable table, create, edit, view, archive."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from services import skills as skill_lib
from ui import components as ui
from ui.nav import PAGES
from ui.state import get_orch


def _skill_options(extra: list[str]) -> list[str]:
    return sorted(set(skill_lib.SKILLS) | set(extra), key=str.lower)


@st.dialog("Job details", width="large")
def job_dialog(job: dict | None) -> None:
    o = get_orch()
    editing = job is not None
    job = job or {}
    with st.form("job_form", border=False):
        title = st.text_input("Job title *", value=job.get("title", ""), placeholder="e.g. Backend Engineer")
        c1, c2 = st.columns(2)
        dept = c1.text_input("Department *", value=job.get("department", ""))
        loc = c2.text_input("Location *", value=job.get("location", ""), placeholder="e.g. Remote, Delhi NCR")
        desc = st.text_area("Description *", value=job.get("description", ""), height=140,
                            placeholder="What the person will do and what good looks like.")
        req_default = job.get("required_skills", [])
        pref_default = job.get("preferred_skills", [])
        opts = _skill_options(req_default + pref_default)
        req = st.multiselect("Required skills *", opts, default=req_default, accept_new_options=True,
                             help="Pick from the list or type a new skill and press Enter.")
        pref = st.multiselect("Preferred skills", opts, default=pref_default, accept_new_options=True)
        exp = st.number_input("Minimum experience (years)", min_value=0.0, max_value=40.0, step=0.5,
                              value=float(job.get("min_experience", 0) or 0))
        submitted = st.form_submit_button("Save changes" if editing else "Create job", type="primary")
    if submitted:
        form = {"title": title, "department": dept, "location": loc, "description": desc,
                "required_skills": req, "preferred_skills": pref, "min_experience": exp}
        if editing:
            errors = o.update_job(job["id"], form)
        else:
            new_id, errors = o.create_job(form)
        if errors:
            for e in errors:
                st.error(e)
        else:
            st.session_state["jobs_flash"] = "Job updated." if editing else "Job created."
            if not editing:
                st.session_state["selected_job_id"] = new_id
            st.rerun()


def render() -> None:
    o = get_orch()
    if ui.page_header("Workspace", "Jobs", "Create and manage the roles you are hiring for.", "Create job", "jobs_new", banner_key="jobs"):
        job_dialog(None)
    if flash := st.session_state.pop("jobs_flash", None):
        st.success(flash)

    c1, c2 = st.columns([3, 1])
    search = c1.text_input("Search jobs", placeholder="Search by title, department or location", label_visibility="collapsed")
    choice = c2.selectbox("Status filter", ["Active", "Archived", "All"], label_visibility="collapsed")
    jobs = o.repo.list_jobs(search.strip(), {"Active": "active", "Archived": "archived"}.get(choice))

    if not jobs:
        ui.empty_state("No jobs found", "Create a job to start receiving applications." if not search else "Try a different search.")
        ui.footer()
        return

    df = pd.DataFrame([{
        "Title": j["title"], "Department": j["department"], "Location": j["location"],
        "Status": j["status"].capitalize(), "Applications": j["application_count"],
        "Created": ui.fmt_date(j["created_at"]),
    } for j in jobs])
    sel = ui.df_view(df, "jobs_table")
    job = jobs[sel] if sel is not None else None
    if job is None and st.session_state.get("selected_job_id"):
        job = next((j for j in jobs if j["id"] == st.session_state["selected_job_id"]), None)
    if job is None:
        st.caption("Select a row to see job details.")
        ui.footer()
        return
    st.session_state["selected_job_id"] = job["id"]

    ui.section(job["title"])
    h1, h2, h3, h4 = st.columns([1, 1, 1, 3])
    if h1.button("Edit", icon=":material/edit:", key="job_edit"):
        job_dialog(job)
    if job["status"] == "active":
        if h2.button("Archive", icon=":material/archive:", key="job_archive"):
            o.archive_job(job["id"])
            st.session_state["jobs_flash"] = "Job archived. Its applications are kept."
            st.rerun()
    else:
        if h2.button("Reopen", icon=":material/unarchive:", key="job_reopen"):
            o.reopen_job(job["id"])
            st.rerun()
    if h3.button("Rankings", icon=":material/leaderboard:", key="job_rank"):
        st.session_state["matching_job_id"] = job["id"]
        st.switch_page(PAGES["matching"])

    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"**{job['department']}** , {job['location']}")
        st.write(job["description"])
    with right:
        st.markdown("**Required skills**")
        st.markdown(ui.pills([{"skill": s, "how": "required"} for s in job["required_skills"]], "ok"), unsafe_allow_html=True)
        st.markdown("**Preferred skills**")
        st.markdown(ui.pills([{"skill": s, "how": "preferred"} for s in job["preferred_skills"]], ""), unsafe_allow_html=True)
        st.markdown(f"**Minimum experience:** {job['min_experience']:g} years")

    ui.section("Applicants")
    apps = o.repo.list_applications(job_id=job["id"])
    if not apps:
        st.caption("No applicants yet. Upload resumes and choose this job.")
    else:
        st.dataframe(pd.DataFrame([{
            "Candidate": a["candidate_name"], "Status": ui.config.STATUS_LABEL.get(a["status"], a["status"]),
            "Overall match": ui.pct(a["total"]) if a["total"] is not None else "Not scored",
            "Applied": ui.fmt_date(a["created_at"]),
        } for a in apps]), hide_index=True, width="stretch")
    ui.footer()
