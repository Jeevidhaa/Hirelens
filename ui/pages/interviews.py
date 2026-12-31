"""Interviews: schedule, reschedule, cancel, feedback, with overlap protection."""
from __future__ import annotations

from datetime import date, datetime, time

import pandas as pd
import streamlit as st

from services import interviews as rules
from ui import components as ui
from ui.state import get_orch


def _table(items: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{
        "Candidate": i["candidate_name"], "Job": i["job_title"], "Interviewer": i["interviewer"],
        "Date": ui.fmt_date(i["start_time"]), "Time": i["start_time"][11:16], "Duration": f"{i['duration_minutes']} min",
        "Mode": i["mode"], "Status": i["status"].capitalize(), "Feedback": "Yes" if i["feedback_count"] else "No",
    } for i in items])


@st.dialog("Schedule interview", width="large")
def schedule_dialog(existing: dict | None = None) -> None:
    o = get_orch()
    if existing is None:
        eligible = [a for a in o.repo.list_applications() if a["status"] in ("new", "under_review", "shortlisted", "interview")]
        if not eligible:
            st.info("No candidates are ready. Save resumes against a job first, then shortlist someone.")
            return
        app_id = st.selectbox("Candidate and job", [a["id"] for a in eligible],
                              format_func=lambda i: next(f"{a['candidate_name']} , {a['job_title']} ({ui.config.STATUS_LABEL[a['status']]})" for a in eligible if a["id"] == i))
        chosen = next(a for a in eligible if a["id"] == app_id)
        if chosen["status"] in ("new", "under_review"):
            st.warning("This candidate is not shortlisted yet. Interviews are only booked after you approve them.", icon=":material/rule:")
            reason = st.text_input("Reason for shortlisting", value="Shortlisted after reviewing score and evidence")
            if st.button("Shortlist this candidate now", type="primary", icon=":material/check_circle:"):
                errs = o.change_status(app_id, "shortlisted", reason)
                if errs:
                    st.error(errs[0])
                else:
                    st.rerun(scope="fragment")
            return
    else:
        app_id = existing["application_id"]
        st.markdown(f"**{existing['candidate_name']}** , {existing['job_title']}")
    names = o.repo.interviewer_names()
    key_id = existing["id"] if existing else "new"
    interviewer = st.text_input("Interviewer name *", value=existing["interviewer"] if existing else "",
                                placeholder="Full name of the interviewer", key=f"iv_name_{key_id}")
    if names:
        st.caption("Used before: " + ", ".join(names))
    base = datetime.fromisoformat(existing["start_time"]) if existing else None
    c1, c2, c3 = st.columns(3)
    day = c1.date_input("Date (DD/MM/YYYY)", value=base.date() if base else date.today(), format="DD/MM/YYYY", key=f"iv_day_{key_id}")
    t = c2.time_input("Start time", value=base.time() if base else time(10, 0), step=900, key=f"iv_time_{key_id}")
    minutes = c3.selectbox("Duration (minutes)", [30, 45, 60, 90], index=[30, 45, 60, 90].index(existing["duration_minutes"]) if existing and existing["duration_minutes"] in [30, 45, 60, 90] else 2)
    mode = st.selectbox("Mode", rules.MODES, index=rules.MODES.index(existing["mode"]) if existing and existing["mode"] in rules.MODES else 0)
    notes = st.text_input("Notes", value=existing["notes"] if existing else "")
    start = datetime.combine(day, t)
    if interviewer.strip():
        booked = [i for i in o.repo.list_interviews(interviewer=interviewer.strip()) if i["status"] == "scheduled" and i["start_time"][:10] == day.isoformat()]
        st.markdown(f"**{interviewer.strip()} on {day.strftime('%d/%m/%Y')}**")
        if booked:
            st.dataframe(_table(booked)[["Time", "Duration", "Candidate"]], hide_index=True, width="stretch")
        else:
            st.caption("No bookings that day.")
        slots = rules.suggest_slots([i for i in booked if not existing or i["id"] != existing["id"]], datetime.combine(day, time(0, 0)), minutes)
        if slots:
            st.caption("Free slots: " + ", ".join(s.strftime("%H:%M") for s in slots))
    if start < datetime.now():
        st.warning("This time is in the past.")
    if st.button("Save changes" if existing else "Schedule", type="primary"):
        if existing:
            errs = o.interviews.reschedule(existing["id"], interviewer, start, minutes, mode, notes)
        else:
            _, errs = o.interviews.schedule(app_id, interviewer, start, minutes, mode, notes)
        if errs:
            for e in errs:
                st.error(e)
        else:
            st.session_state["iv_flash"] = "Interview saved."
            st.rerun()


@st.dialog("Interview feedback", width="large")
def feedback_dialog(iv: dict) -> None:
    o = get_orch()
    st.markdown(f"**{iv['candidate_name']}** , {iv['job_title']} , {ui.fmt_dt(iv['start_time'])}")
    with st.form("fb_form", border=False):
        a, b = st.columns(2)
        tech = a.slider("Technical skills", 1, 5, 3)
        comm = b.slider("Communication", 1, 5, 3)
        prob = a.slider("Problem solving", 1, 5, 3)
        cult = b.slider("Culture fit", 1, 5, 3)
        rec = st.selectbox("Recommendation", rules.RECOMMENDATIONS, index=2)
        comments = st.text_area("Comments *", height=100)
        if st.form_submit_button("Save feedback", type="primary"):
            errs = o.interviews.record_feedback(iv["id"], {"technical": tech, "communication": comm, "problem_solving": prob,
                                                           "culture_fit": cult, "recommendation": rec, "comments": comments})
            if errs:
                for e in errs:
                    st.error(e)
            else:
                st.session_state["iv_flash"] = "Feedback saved."
                st.rerun()


def render() -> None:
    o = get_orch()
    if ui.page_header("Hiring", "Interviews", "Schedule, reschedule and cancel interviews. Overlapping bookings are blocked.", "Schedule interview", "iv_new", banner_key="interviews"):
        schedule_dialog(None)
    if msg := st.session_state.pop("iv_flash", None):
        st.success(msg)
    now = datetime.now().replace(microsecond=0).isoformat()
    allv = o.repo.list_interviews()
    upcoming = [i for i in allv if i["status"] == "scheduled" and i["start_time"] >= now]
    past = [i for i in allv if i not in upcoming]
    if not allv:
        ui.empty_state("No interviews yet", "Shortlist a candidate, then use Schedule interview. The system checks the interviewer for overlaps.")
        ui.footer()
        return
    tab_a, tab_b = st.tabs([f"Upcoming ({len(upcoming)})", f"Past and cancelled ({len(past)})"])
    picked = None
    with tab_a:
        if upcoming:
            s = ui.df_view(_table(upcoming), "iv_up")
            picked = upcoming[s] if s is not None else picked
        else:
            st.caption("No upcoming interviews.")
    with tab_b:
        if past:
            s = ui.df_view(_table(past), "iv_past")
            picked = past[s] if s is not None else picked
        else:
            st.caption("Nothing here yet.")
    if not picked:
        st.caption("Select an interview to reschedule, cancel or record feedback.")
        ui.footer()
        return
    ui.section(f"{picked['candidate_name']} with {picked['interviewer']}")
    a, b, c, _ = st.columns([1, 1, 1, 3])
    if picked["status"] == "scheduled":
        if a.button("Reschedule", icon=":material/event_repeat:"):
            schedule_dialog(picked)
        if b.button("Cancel interview", icon=":material/event_busy:"):
            errs = o.interviews.cancel(picked["id"])
            st.error(errs[0]) if errs else st.rerun()
    if picked["status"] != "cancelled" and not picked["feedback_count"]:
        if c.button("Add feedback", icon=":material/rate_review:"):
            feedback_dialog(picked)
    for f in o.repo.list_feedback(interview_id=picked["id"]):
        st.markdown(f"**Recommendation: {f['recommendation']}**")
        st.caption(f"Technical {f['technical']}/5 , Communication {f['communication']}/5 , Problem solving {f['problem_solving']}/5 , Culture fit {f['culture_fit']}/5")
        st.write(f["comments"])
    ui.footer()
