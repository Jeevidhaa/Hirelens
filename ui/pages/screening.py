"""Resume Screening: multi-file upload, per-file status, editable review, save."""
from __future__ import annotations

import hashlib

import pandas as pd
import streamlit as st

import config
from services import skills as skill_lib
from services import validation
from ui import components as ui
from ui.nav import PAGES
from ui.state import get_orch

STATUS_TEXT = {
    "queued": "Queued", "review_required": "Review required", "complete": "Complete",
    "failed": "Failed", "needs_ocr": "Needs OCR (not supported)",
}


def _items() -> dict:
    return st.session_state.setdefault("screen_items", {})


def _process(files) -> None:
    o = get_orch()
    items = _items()
    new = []
    for f in files:
        data = f.getvalue()
        uid = hashlib.md5(data + f.name.encode()).hexdigest()[:12]
        if uid not in items:
            items[uid] = {"uid": uid, "name": f.name, "data": data, "status": "queued", "draft": None, "message": ""}
            new.append(uid)
    if not new:
        st.info("These files are already in the list below.")
        return
    bar = st.progress(0.0, text="Extracting text")
    for n, uid in enumerate(new, start=1):
        it = items[uid]
        draft = o.screen_file(it["name"], it["data"])
        it["draft"], it["status"] = draft, draft["status"]
        it["message"] = draft["error"] or ("; ".join(draft["warnings"]) if draft["warnings"] else "Ready for review")
        bar.progress(n / len(new), text=f"Processed {n} of {len(new)}")
    bar.empty()


def _form(it: dict, job_ids: list[str]) -> None:
    o = get_orch()
    d, p = it["draft"], it["draft"]["profile"]
    uid = it["uid"]
    if d["existing_candidate"]:
        st.warning(f"A candidate with this email already exists ({d['existing_candidate']['name']}). "
                   "Saving will update that profile and add this resume instead of creating a duplicate.")
    if p["unknown_fields"]:
        st.info("Not found in the resume: " + ", ".join(f.replace("_", " ") for f in p["unknown_fields"]) +
                ". Leave blank if the information is not available; nothing is guessed.")
    with st.form(f"form_{uid}", border=False):
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Full name *", value=p["name"], key=f"n_{uid}")
        email = c2.text_input("Email", value=p["email"], key=f"e_{uid}")
        phone = c3.text_input("Phone", value=p["phone"], key=f"p_{uid}")
        c4, c5 = st.columns([1, 3])
        exp = c4.text_input("Experience (years)", value="" if p["experience_years"] is None else f"{p['experience_years']:g}",
                            help=f"Source: {p['experience_source']}. Blank means unknown.", key=f"x_{uid}")
        opts = sorted(set(skill_lib.SKILLS) | set(p["skills"]), key=str.lower)
        skills = c5.multiselect("Skills", opts, default=p["skills"], accept_new_options=True, key=f"s_{uid}")
        edu = st.text_area("Education (one per line)", value="\n".join(p["education"]), height=80, key=f"ed_{uid}")
        c6, c7 = st.columns(2)
        proj = c6.text_area("Projects (one per line)", value="\n".join(p["projects"]), height=110, key=f"pr_{uid}")
        work = c7.text_area("Work experience and internships (Role | Organisation | Dates, one per line)",
                            value=validation.entries_to_text(p.get("experience_entries", [])), height=110, key=f"wk_{uid}",
                            help="Internships count. Add or fix lines if something was missed.")
        saved = st.form_submit_button("Save candidate", type="primary")
    if saved:
        if not job_ids:
            st.error("Choose at least one job in 'Apply to job(s)' above, otherwise the candidate cannot be ranked or shown under a job.")
            return
        form = {"name": name, "email": email, "phone": phone, "experience_years": exp, "skills": skills,
                "education": edu, "projects": proj, "experience_entries": work, "experience_source": p["experience_source"]}
        res = o.save_screened(d, form, it["data"], job_ids)
        if res["ok"]:
            it["status"] = "complete"
            it["message"] = f"Saved ({len(res['applications'])} application(s))" + (" , " + " ".join(res["notes"]) if res["notes"] else "")
            st.rerun()
        else:
            for e in res["errors"]:
                st.error(e)


def render() -> None:
    o = get_orch()
    ui.page_header("Hiring", "Resume Screening", "Upload resumes, review the extracted details, then save them to a job.", banner_key="screening")
    jobs = o.repo.list_jobs(status="active")
    labels = {j["id"]: j["title"] for j in jobs}

    a, b = st.columns([2, 3])
    with a:
        job_ids = st.multiselect("Apply to job(s) *", list(labels), default=list(labels)[:1] if len(labels) == 1 else None,
                                 format_func=labels.get, placeholder="Choose one or more jobs",
                                 help="Candidates are scored against each selected job. Required to save.")
    with b:
        files = st.file_uploader("Resumes", type=["pdf", "docx", "txt"], accept_multiple_files=True,
                                 help=f"PDF, DOCX or TXT, up to {config.MAX_FILE_MB} MB each.")
    if not jobs:
        st.warning("There are no active jobs yet. Create a job first so candidates can be scored and ranked.", icon=":material/work:")
    c1, c2, _ = st.columns([1, 1, 3])
    if c1.button("Process files", type="primary", disabled=not files, icon=":material/play_arrow:"):
        _process(files)
    if c2.button("Clear list", disabled=not _items(), icon=":material/delete_sweep:"):
        st.session_state["screen_items"] = {}
        st.rerun()

    items = list(_items().values())
    if not items:
        ui.empty_state("No files processed", "Choose files above and press Process files. "
                       "Scanned image-only PDFs are reported clearly because OCR is not included in this version.")
        ui.footer()
        return

    ui.section("File status")
    st.dataframe(pd.DataFrame([{"File": i["name"], "Status": STATUS_TEXT.get(i["status"], i["status"]),
                                "Detail": i["message"]} for i in items]), hide_index=True, width="stretch")
    failed = [i for i in items if i["status"] in ("failed", "needs_ocr")]
    if failed:
        st.warning(f"{len(failed)} file(s) could not be processed. The other files are unaffected.")

    pending = [i for i in items if i["status"] == "review_required"]
    if pending:
        st.warning(f"{len(pending)} resume(s) are read but NOT saved yet. They will not appear in Candidates or Rankings until you press Save below.",
                   icon=":material/save:")
        if not job_ids:
            st.error("Choose the job above before saving.")
        ui.section("Review and correct")
        st.caption("Edit anything that looks wrong, then save each candidate. Nothing is saved until you press Save.")
        for it in pending:
            with st.expander(f"{it['name']}  ,  {it['draft']['profile']['name'] or 'Name not found'}", expanded=len(pending) == 1):
                _form(it, job_ids)
        if len(pending) > 1 and job_ids and st.button("Save all remaining as extracted", icon=":material/done_all:",
                                          help="Skips editing. Files whose name is missing will be reported, not saved."):
            ok = 0
            for it in pending:
                p = it["draft"]["profile"]
                res = o.save_screened(it["draft"], {**p, "skills": p["skills"], "education": p["education"]}, it["data"], job_ids)
                if res["ok"]:
                    it["status"], it["message"] = "complete", "Saved without manual edits"
                    ok += 1
                else:
                    it["message"] = " ".join(res["errors"])
            st.success(f"Saved {ok} of {len(pending)}. Check the status table for any that need attention.")
            st.rerun()
    done = [i for i in items if i["status"] == "complete"]
    if done and not pending:
        st.success("All processed files are saved and linked to the job. Open Matching and Rankings to compare them.")
        st.page_link(PAGES["matching"], label="Go to Matching and Rankings", icon=":material/leaderboard:")
    ui.footer()
