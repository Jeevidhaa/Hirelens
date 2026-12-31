"""Candidates: search/filter, profile tabs (Overview, Resume, Match Analysis, Evidence, Interviews)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import config
from services import ai, retrieval, validation
from services import skills as skill_lib
from ui import components as ui
from ui.nav import PAGES
from ui.state import get_orch


def _filters(o):
    c1, c2, c3, c4 = st.columns([2, 2, 2, 2])
    q = c1.text_input("Search", placeholder="Name or email", label_visibility="collapsed")
    jobs = {j["id"]: j["title"] for j in o.repo.list_jobs()}
    job_id = c2.selectbox("Job", [None, *jobs], format_func=lambda x: "All jobs" if x is None else jobs[x], label_visibility="collapsed")
    status = c3.selectbox("Status", [None, *[k for k, _ in config.PIPELINE_STATUSES]],
                          format_func=lambda x: "Any status" if x is None else config.STATUS_LABEL[x], label_visibility="collapsed")
    all_skills = sorted({s for c in o.repo.list_candidates() for s in c["skills"]}, key=str.lower)
    skills = c4.multiselect("Skills", all_skills, placeholder="Skills (all must match)", label_visibility="collapsed")
    d1, d2, _ = st.columns([2, 2, 4])
    min_exp = d1.slider("Minimum experience (years)", 0.0, 15.0, 0.0, 0.5)
    inc_unknown = d2.checkbox("Include unknown experience", value=True)
    return q.strip().lower(), job_id, status, skills, min_exp, inc_unknown


def _rows(o, q, job_id, status, skills, min_exp, inc_unknown):
    apps_by = {}
    for a in o.repo.list_applications():
        apps_by.setdefault(a["candidate_id"], []).append(a)
    out = []
    for c in o.repo.list_candidates():
        apps = apps_by.get(c["id"], [])
        if q and q not in (c["name"] or "").lower() and q not in (c["email"] or "").lower():
            continue
        if job_id and not any(a["job_id"] == job_id for a in apps):
            continue
        if status and not any(a["status"] == status and (not job_id or a["job_id"] == job_id) for a in apps):
            continue
        if skills and not all(skill_lib.key(s) in {skill_lib.key(x) for x in c["skills"]} for s in skills):
            continue
        exp = c["experience_years"]
        if exp is None:
            if not inc_unknown and min_exp > 0:
                continue
        elif exp < min_exp:
            continue
        out.append((c, apps))
    return out


def _tab_overview(o, c, apps):
    if c["unknown_fields"]:
        st.info("Not found in the resume: " + ", ".join(f.replace("_", " ") for f in c["unknown_fields"]) + ".")
    with st.form(f"cand_form_{c['id']}", border=False):
        a, b, d = st.columns(3)
        name = a.text_input("Full name *", c["name"])
        email = b.text_input("Email", c["email"] or "")
        phone = d.text_input("Phone", c["phone"] or "")
        e1, e2 = st.columns([1, 3])
        exp = e1.text_input("Experience (years)", "" if c["experience_years"] is None else f"{c['experience_years']:g}",
                            help=f"Source: {c['experience_source']}. Blank means unknown.")
        opts = sorted(set(skill_lib.SKILLS) | set(c["skills"]), key=str.lower)
        skills = e2.multiselect("Skills", opts, default=c["skills"], accept_new_options=True)
        edu = st.text_area("Education (one per line)", "\n".join(c["education"]), height=80)
        f1, f2 = st.columns(2)
        proj = f1.text_area("Projects (one per line)", "\n".join(c["projects"]), height=110)
        work = f2.text_area("Work experience and internships (Role | Organisation | Dates, one per line)",
                            validation.entries_to_text(c.get("experience_entries", [])), height=110)
        notes = st.text_area("Recruiter notes", c["notes"], height=70)
        if st.form_submit_button("Save corrections", type="primary"):
            errs = o.update_candidate(c["id"], {"name": name, "email": email, "phone": phone, "experience_years": exp,
                                                "skills": skills, "education": edu, "projects": proj, "experience_entries": work,
                                                "notes": notes, "experience_source": "corrected by recruiter" if exp else "unknown"})
            if errs:
                for e in errs:
                    st.error(e)
            else:
                st.success("Saved. Scores for this candidate were recalculated.")
                st.rerun()
    if st.button("Re-scan resume for work history and skills", key=f"rescan_{c['id']}", icon=":material/refresh:",
                 help="Re-reads the stored resume with the current parser. Your other edits are kept."):
        out = o.rescan_candidate(c["id"])
        st.success(f"Found {out['entries']} role(s): {', '.join(out['organizations']) or 'none'}.") if out["ok"] else st.error(out["message"])
    ui.section("Applications")
    if apps:
        for a in apps:
            x, y, z, w = st.columns([3, 2, 1.5, 1.6], vertical_alignment="center")
            x.markdown(f"**{a['job_title']}**")
            with y:
                ui.status_badge(a["status"])
            z.write(ui.pct(a["total"]) if a["total"] is not None else "Not scored")
            if a["status"] in ("new", "under_review") and w.button("Shortlist", key=f"sl_{a['id']}", type="primary"):
                errs = o.change_status(a["id"], "shortlisted", "Shortlisted from the candidate profile after review")
                st.error(errs[0]) if errs else st.rerun()
    else:
        st.caption("Not applied to any job yet.")
    open_jobs = [j for j in o.repo.list_jobs(status="active") if j["id"] not in {a["job_id"] for a in apps}]
    if open_jobs:
        j1, j2 = st.columns([3, 1])
        pick = j1.selectbox("Add to another job", [j["id"] for j in open_jobs], format_func=lambda i: next(j["title"] for j in open_jobs if j["id"] == i),
                            key=f"addjob_{c['id']}")
        if j2.button("Add", key=f"addbtn_{c['id']}"):
            _, errs = o.apply_to_job(c["id"], pick)
            st.error(errs[0]) if errs else st.rerun()


def _tab_resume(o, c):
    resumes = o.repo.list_resumes(c["id"])
    if not resumes:
        st.caption("No resume stored.")
        return
    for r in resumes:
        st.markdown(f"**{r['file_name']}**  ,  {r['file_type'].upper()}  ,  {r['size_bytes'] / 1024:.0f} KB"
                    + (f"  ,  {r['page_count']} page(s)" if r["page_count"] else "") + f"  ,  uploaded {r['created_at'][:10]}")
        for w in r["warnings"]:
            st.warning(w)
        data = o.resume_bytes(r)
        if data:
            st.download_button("Download original", data, file_name=r["file_name"], key=f"dl_{r['id']}", icon=":material/download:")
        with st.expander("Extracted text"):
            st.text(r["text"])


def _tab_match(o, c, apps):
    scored = [a for a in apps if a["match_details"]]
    if not scored:
        st.caption("Apply this candidate to a job to see a match analysis.")
        return
    pick = st.selectbox("Job", [a["id"] for a in scored], format_func=lambda i: next(a["job_title"] for a in scored if a["id"] == i), key=f"ma_{c['id']}")
    render = next(a for a in scored if a["id"] == pick)
    ui.render_match(render["match_details"])


def _tab_evidence(o, c, apps):
    st.caption(f"Search method: {o.index.label}. Snippets are quoted from the resume; nothing below is generated unless labelled as an AI explanation.")
    if apps:
        pick = st.selectbox("Evidence for job", [a["job_id"] for a in apps], format_func=lambda i: next(a["job_title"] for a in apps if a["job_id"] == i),
                            key=f"ev_{c['id']}")
        job = o.repo.get_job(pick)
        reqs = job["required_skills"] + job["preferred_skills"]
        ev = retrieval.evidence_for_requirements(o.repo, c["id"], reqs, index=o.index)
        collected = []
        for req in reqs:
            hits = ev.get(req, [])
            with st.expander(f"{req}  ,  {len(hits)} snippet(s)" if hits else f"{req}  ,  no supporting text found"):
                if not hits:
                    st.caption("The resume does not mention this skill. This does not mean the candidate lacks it, only that no evidence was found.")
                for h in hits:
                    st.markdown(ui.snippet_html(h), unsafe_allow_html=True)
                    collected.append(h)
        if ai.is_configured():
            if st.button("Explain with Gemini (retrieved snippets only)", key=f"ai_{c['id']}", icon=":material/auto_awesome:"):
                ok, text = ai.explain_with_evidence(job["title"], reqs, collected[:12])
                if ok:
                    st.markdown(f'<div class="hl-ai"><b>AI explanation</b>, generated only from the snippets above<br>{text}</div>', unsafe_allow_html=True)
                else:
                    st.warning(text)
        else:
            st.caption("Optional AI explanation is off. Set GEMINI_API_KEY to enable it.")
    ui.section("Ask this resume a question")
    q = st.text_input("Question", placeholder="e.g. Which databases has the candidate used?", key=f"q_{c['id']}")
    if q.strip():
        hits = retrieval.retrieve(o.repo, candidate_id=c["id"], query=q, k=3, index=o.index)
        if not hits:
            st.info("No relevant text found in this resume for that question.")
        for h in hits:
            st.markdown(ui.snippet_html(h) + f"<div style='font-size:0.75rem;color:#6B7A74'>relevance score {h['score']}</div>", unsafe_allow_html=True)


def _tab_interviews(o, c):
    ivs = o.repo.list_interviews(candidate_id=c["id"])
    if not ivs:
        st.caption("No interviews yet. Shortlist the candidate, then schedule from the Interviews page.")
    else:
        st.dataframe(pd.DataFrame([{"When": ui.fmt_dt(i["start_time"]), "Job": i["job_title"], "Interviewer": i["interviewer"],
                                    "Duration": f"{i['duration_minutes']} min", "Status": i["status"].capitalize()} for i in ivs]),
                     hide_index=True, width="stretch")
    fb = o.repo.list_feedback(candidate_id=c["id"])
    ui.section("Feedback")
    if not fb:
        st.caption("No feedback recorded.")
    for f in fb:
        st.markdown(f"**{f['job_title']}** with {f['interviewer']} , {ui.fmt_dt(f['start_time'])} , recommendation: **{f['recommendation']}**")
        st.caption(f"Technical {f['technical']}/5 , Communication {f['communication']}/5 , Problem solving {f['problem_solving']}/5 , Culture fit {f['culture_fit']}/5")
        st.write(f["comments"])


def render() -> None:
    o = get_orch()
    ui.page_header("Workspace", "Candidates", "Search saved candidates and review their profile, evidence and interviews.", banner_key="candidates")
    rows = _rows(o, *_filters(o))
    pending = [i for i in st.session_state.get("screen_items", {}).values() if i["status"] == "review_required"]
    if pending:
        st.warning(f"{len(pending)} uploaded resume(s) are waiting for review and are not saved, so they are not listed here.", icon=":material/save:")
        st.page_link(PAGES["screening"], label="Review and save them", icon=":material/arrow_forward:")
    if not rows:
        ui.empty_state("No candidates found", "Upload resumes on the Resume Screening page, or adjust the filters.")
        st.page_link(PAGES["screening"], label="Go to Resume Screening", icon=":material/upload_file:")
        ui.footer()
        return
    df = pd.DataFrame([{
        "Name": c["name"] or "Unnamed", "Email": c["email"] or "Unknown",
        "Experience": "Unknown" if c["experience_years"] is None else f"{c['experience_years']:g} yrs",
        "Top skills": ", ".join(c["skills"][:4]), "Organisations": ", ".join(c["organizations"][:3]) or "None found", "Jobs": len(apps),
        "Data": "Demo" if c["is_demo"] else "Recruiter",
    } for c, apps in rows])
    sel = ui.df_view(df, "cand_table", height=260)
    cid = rows[sel][0]["id"] if sel is not None else st.session_state.get("selected_candidate_id")
    chosen = next(((c, a) for c, a in rows if c["id"] == cid), None)
    if not chosen:
        st.caption("Select a row to open the profile.")
        ui.footer()
        return
    st.session_state["selected_candidate_id"] = chosen[0]["id"]
    c, apps = o.repo.get_candidate(chosen[0]["id"]), o.repo.list_applications(candidate_id=chosen[0]["id"])
    ui.section(c["name"] or "Unnamed candidate")
    t1, t2, t3, t4, t5 = st.tabs(["Overview", "Resume", "Match Analysis", "Evidence", "Interviews"])
    with t1:
        _tab_overview(o, c, apps)
    with t2:
        _tab_resume(o, c)
    with t3:
        _tab_match(o, c, apps)
    with t4:
        _tab_evidence(o, c, apps)
    with t5:
        _tab_interviews(o, c)
    ui.footer()
