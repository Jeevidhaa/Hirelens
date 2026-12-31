"""HireLens entry point. Run with:  streamlit run app.py"""
import os

import streamlit as st

import config

st.set_page_config(page_title=f"{config.APP_NAME} | Recruitment Assistant", page_icon=":material/search_insights:",
                   layout="wide", initial_sidebar_state="collapsed")

from ui import components, nav  # noqa: E402
from ui.pages import agents, candidates, interviews, jobs, matching, overview, reports, screening, settings  # noqa: E402

components.inject_css()


START = os.getenv("HIRELENS_START_PAGE", "overview")  # used by automated page tests


def _page(fn, title, icon, path, default=False):
    return st.Page(fn, title=title, icon=icon, url_path=path, default=(path == START))


nav.PAGES.update({
    "overview": _page(overview.render, "Overview", ":material/dashboard:", "overview", True),
    "jobs": _page(jobs.render, "Jobs", ":material/work:", "jobs"),
    "candidates": _page(candidates.render, "Candidates", ":material/groups:", "candidates"),
    "screening": _page(screening.render, "Resume Screening", ":material/upload_file:", "screening"),
    "matching": _page(matching.render, "Matching and Rankings", ":material/leaderboard:", "matching"),
    "interviews": _page(interviews.render, "Interviews", ":material/event:", "interviews"),
    "reports": _page(reports.render, "Reports", ":material/bar_chart:", "reports"),
    "agents": _page(agents.render, "Agent Activity", ":material/hub:", "agents"),
    "settings": _page(settings.render, "Settings", ":material/settings:", "settings"),
})
P = nav.PAGES
page = st.navigation({
    "Workspace": [P["overview"], P["jobs"], P["candidates"]],
    "Hiring": [P["screening"], P["matching"], P["interviews"]],
    "Insights": [P["reports"], P["agents"], P["settings"]],
}, position="hidden")
components.navbar()
pending = [i for i in st.session_state.get("screen_items", {}).values() if i["status"] == "review_required"]
if pending and page.url_path != "screening":
    st.warning(f"{len(pending)} resume(s) are waiting for review and are not saved yet. Open Screening to review and save them.",
               icon=":material/save:")
page.run()
