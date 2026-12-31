"""Landing page: a deployed-site style home (hero, live workspace, about, need, features, steps, architecture, CTA)."""
from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

import config
from ui import components as ui
from ui.icons import icon_img
from ui.nav import PAGES
from ui.state import get_orch


def _tile(icon: str, head: str, text: str, dark: bool = False, size: int = 76) -> str:
    kw = {"bg": "#FFFFFF", "fg": "#315B52"} if dark else {}
    return f'<div class="hl-tile{" dark" if dark else ""}">{icon_img(icon, size, **kw)}<h4>{head}</h4><p>{text}</p></div>'


def _heading(kicker: str, title: str, sub: str = "") -> None:
    st.markdown(f'<div class="hl-kicker">{kicker}</div><div class="hl-h2">{title}</div>' + (f'<div class="hl-sub">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


def render() -> None:
    o = get_orch()
    counts = o.repo.counts()

    # ------------------------------------------------------------------ hero
    with st.container(key="hero"):
        left, right = st.columns([1.15, 1], gap="large", vertical_alignment="center")
        with left:
            st.markdown('<p class="eyebrow">AI recruitment assistant</p><div class="rule"></div>'
                        "<h1>Hire with evidence, not guesswork</h1>"
                        '<p class="lead">Upload resumes, see every candidate ranked for the job, and read exactly why. '
                        "Book interviews without clashes. You make every decision.</p>", unsafe_allow_html=True)
            b1, b2, _ = st.columns([1, 1, 0.5])
            if b1.button("Create a job", type="primary", width="stretch", key="hero_job"):
                st.switch_page(PAGES["jobs"])
            if b2.button("Upload resumes", width="stretch", key="hero_up"):
                st.switch_page(PAGES["screening"])
        with right:
            photo = ui.photo_uri("hero.jpg") or ui.photo_uri("hero.png")
            if photo:
                st.markdown(f'<img src="{photo}" style="border-radius:12px;width:100%;object-fit:cover;max-height:380px" alt=""/>', unsafe_allow_html=True)
            else:
                st.markdown(f'<img src="{ui.asset_uri("hero.svg")}" alt="Resume, ranking and interview calendar"/>', unsafe_allow_html=True)

    # ------------------------------------------------------- live workspace
    with st.container(key="band_cream_workspace"):
        _heading("Recruiter dashboard", "Your workspace today")
        ui.kpi_row([
            ("Active jobs", counts["active_jobs"], "Jobs open for applications"),
            ("Candidates", counts["candidates"], "People saved in the database"),
            ("Under review", counts["under_review"], "New or under review"),
            ("Shortlisted", counts["shortlisted"], "Shortlisted by a recruiter"),
            ("Upcoming interviews", counts["upcoming_interviews"], "Scheduled from now onward"),
        ])
        if counts["candidates"] == 0 and counts["active_jobs"] == 0:
            ui.empty_state("Nothing here yet", "Create a job, then upload resumes. Your pipeline and activity will appear here.")
        else:
            l, r = st.columns([3, 2], gap="large")
            with l:
                pc = o.repo.pipeline_counts()
                df = pd.DataFrame({"Status": [label for _, label in config.PIPELINE_STATUSES],
                                   "Applications": [pc.get(k, 0) for k, _ in config.PIPELINE_STATUSES]})
                st.markdown("#### Recruitment pipeline")
                if df["Applications"].sum() == 0:
                    st.caption("No applications yet. Upload resumes and link them to a job.")
                else:
                    st.bar_chart(df, x="Status", y="Applications", color="#315B52", horizontal=True, height=280)
            with r:
                st.markdown("#### Upcoming interviews")
                now = datetime.now().replace(microsecond=0).isoformat()
                upcoming = [i for i in o.repo.list_interviews(status="scheduled") if i["start_time"] >= now][:5]
                if upcoming:
                    st.dataframe(pd.DataFrame([{"When": ui.fmt_dt(i["start_time"]), "Candidate": i["candidate_name"],
                                                "Interviewer": i["interviewer"]} for i in upcoming]), hide_index=True, width="stretch")
                else:
                    st.caption("No upcoming interviews.")
                st.markdown("#### Recent activity")
                act = o.repo.recent_activity(5)
                for item in act:
                    st.markdown(f"**{ui.fmt_dt(item['created_at'])}** &nbsp; {item['message']}")
                if not act:
                    st.caption("No activity yet.")

    # ----------------------------------------------------------------- about
    with st.container(key="band_white_about"):
        l, r = st.columns([1.15, 1], gap="large", vertical_alignment="center")
        with l:
            _heading("About the project", "A recruiting assistant that shows its working",
                     "HireLens reads each resume, compares it with the job you are hiring for, ranks the candidates and helps "
                     "schedule the interviews. Every score points back to text in the resume, so you can check it.")
            st.markdown('<span class="hl-chip-note">PDF, DOCX and TXT</span><span class="hl-chip-note">Explained scores</span>'
                        '<span class="hl-chip-note">No auto-rejection</span>', unsafe_allow_html=True)
        with r:
            rows = [("person", "Recruiters", "who screen many applicants for one role"),
                    ("group", "Hiring managers", "who want a clear, explained shortlist"),
                    ("calendar", "Interview teams", "who need bookings without double booking")]
            st.markdown("".join(f'<div class="hl-list-row">{icon_img(i, 68)}<div><b>{h}</b><span>{t}</span></div></div>' for i, h, t in rows),
                        unsafe_allow_html=True)

    # ---------------------------------------------------------------- problem
    with st.container(key="band_sage_why"):
        _heading("Why it is needed", "Screening by hand does not scale")
        st.markdown('<div class="hl-grid c4">' + "".join(_tile(i, h, t, dark=True, size=72) for i, h, t in [
            ("clock", "Reading takes hours", "Every resume has a different layout, so the first pass eats the day."),
            ("balance", "Matching is inconsistent", "Two people weigh the same skill differently, or tire and miss one."),
            ("calendar_x", "Calendars clash", "Slots arranged by message and memory lead to double bookings."),
            ("factcheck", "Decisions are hard to defend", "Often nobody can say afterwards why someone was rejected."),
        ]) + "</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------ image banner
    with st.container(key="band_white_flow"):
        _heading("The whole journey", "From a pile of resumes to a booked interview")
        st.markdown(f'<img class="hl-img" src="{ui.asset_uri("pipeline.svg")}" alt="Five steps from resumes to a scheduled interview"/>',
                    unsafe_allow_html=True)

    # --------------------------------------------------------------- features
    with st.container(key="band_cream_features"):
        _heading("What it does", "Everything between a resume and an offer")
        st.markdown('<div class="hl-grid c3">' + "".join(_tile(i, h, t) for i, h, t in [
            ("document", "Reads resumes", "Pulls out contact details, skills, education and work history, including internships. Scanned PDFs are flagged, not guessed."),
            ("checklist", "Matches to one job", "Compares a candidate only with the job you choose. Related skills count as partial matches."),
            ("search", "Finds the evidence", "Searches the resume and shows the exact lines behind each skill, kept apart from any AI text."),
            ("ranking", "Ranks with reasons", "Orders applicants for a job and says why: matched, partial and missing skills, and what needs a human look."),
            ("calendar", "Schedules safely", "A calendar service refuses overlaps, suggests free slots and stores structured feedback."),
            ("chart", "Reports", "A job-wise summary built from the database, ready to download as CSV."),
        ]) + "</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------ steps
    with st.container(key="band_green_steps"):
        _heading("How to use it", "Five steps, in this order")
        steps = [("jobs", "Create a job", "Describe the role and list the skills that matter."),
                 ("screening", "Upload resumes", "Pick the job, review the extracted profile, then Save."),
                 ("matching", "Compare and shortlist", "Read the reasons and evidence, then shortlist with a reason."),
                 ("interviews", "Schedule", "Book shortlisted candidates. Clashes are refused."),
                 ("reports", "Report", "Review the summary and download the CSV.")]
        cols = st.columns(5, gap="medium")
        for n, (col, (key, head, text)) in enumerate(zip(cols, steps), start=1):
            with col:
                st.markdown(f'<div class="hl-tile step"><span class="hl-step-n">{n}</span><h4>{head}</h4><p>{text}</p></div>', unsafe_allow_html=True)
                if st.button("Open", key=f"step_{key}", width="stretch", icon=":material/arrow_forward:"):
                    st.switch_page(PAGES[key])
        st.markdown('<div class="hl-sub" style="margin-top:1.2rem">A resume only becomes a candidate when you press Save, and it must be linked '
                    "to a job before it can be ranked.</div>", unsafe_allow_html=True)

    # ----------------------------------------------------------- architecture
    with st.container(key="band_white_arch"):
        _heading("Under the hood", "Four agents, three MCP servers, one search index")
        st.markdown(f'<img class="hl-img" src="{ui.asset_uri("architecture.svg")}" alt="Architecture diagram"/>', unsafe_allow_html=True)
        g = o.gateway.describe()
        st.markdown('<div class="hl-grid c3">' + "".join(_tile(i, h, t, size=64) for i, h, t in [
            ("hub", "Agents that pass work along", "Screening hands a saved profile to Matching, which forwards it to Ranking. Every message is logged."),
            ("bolt", "Tools through MCP", "A Resume Parser, an ATS and a Calendar run as separate MCP servers that the agents call."),
            ("search", "Search you can inspect", "Resume chunks are filtered to one candidate, then ranked by keyword and vector similarity."),
        ]) + "</div>", unsafe_allow_html=True)
        st.markdown(f'<p style="margin-top:1.2rem"><span class="hl-chip-note">Tools: {"MCP, " + str(len(g["servers"])) + " servers" if g["mode"] == "mcp" else "direct mode"}</span>'
                    f'<span class="hl-chip-note">Search: {o.index.label}</span></p>', unsafe_allow_html=True)
        st.page_link(PAGES["agents"], label="See live agent activity", icon=":material/hub:")

    # ---------------------------------------------------------- responsible use
    with st.container(key="band_sage_ethics"):
        _heading("Responsible use", "Decision support, not decision making")
        st.markdown('<div class="hl-grid c3">' + "".join(_tile(i, h, t, size=72) for i, h, t in [
            ("shield", "Nothing is auto-rejected", "Low scores are flagged for review and stay visible. Only a recruiter can mark someone Not progressed, with a reason."),
            ("lock", "No protected attributes", "Age, gender, photo, religion, caste and disability are never read or used for scoring."),
            ("eye", "Uncertainty is shown", "If experience or a contact detail is missing, it says unknown instead of guessing."),
        ]) + "</div>", unsafe_allow_html=True)

    # -------------------------------------------------------------------- cta
    with st.container(key="band_amber_cta"):
        l, r = st.columns([2, 1], gap="large", vertical_alignment="center")
        with l:
            st.markdown('<div class="hl-h2">Ready to screen your first batch?</div><div class="hl-sub">Create a job, upload a few resumes and '
                        "see the ranking in minutes.</div>", unsafe_allow_html=True)
        with r:
            if st.button("Get started", type="primary", width="stretch", key="cta_start"):
                st.switch_page(PAGES["jobs"])
    ui.footer()
