"""Shared UI helpers: styling, top bar, page header, KPI row, empty states, match breakdown."""
from __future__ import annotations

import base64
import html
from datetime import datetime
from typing import Optional

import pandas as pd
import streamlit as st

import config

PRIMARY = "#315B52"

CSS = """
<style>
html { font-size: 17px; }
.stApp { overflow-x: hidden; }
header[data-testid="stHeader"] { display: none; }
.block-container { padding-top: 0 !important; padding-bottom: 0 !important; max-width: 1240px; }
h1, h2, h3, h4 { color: #202A27; letter-spacing: -0.01em; }
:where(.stMarkdown) p, :where(.stMarkdown) li { font-size: 1.03rem; line-height: 1.6; }
.stApp button p { overflow: visible !important; text-overflow: clip !important; }

/* full-width bands: break out of the centred column and re-pad to the content width */
.st-key-navbar, .st-key-sitefooter, .st-key-hero, [class*="st-key-band_"], .hl-pagehero {
  width: 100vw !important; max-width: 100vw !important; min-width: 100vw !important; flex: none !important;
  margin-left: calc(50% - 50vw) !important; box-sizing: border-box !important;
  padding-left: max(1.4rem, calc((100vw - 1240px) / 2 + 1rem)) !important; padding-right: max(1.4rem, calc((100vw - 1240px) / 2 + 1rem)) !important;
}

/* navbar */
.st-key-navbar { background: #315B52; padding-top: 0.55rem; padding-bottom: 0.55rem; position: sticky; top: 0; z-index: 50;
  box-shadow: 0 2px 8px rgba(32,42,39,0.25); }
.st-key-navbar a { color: #FFFFFF !important; border-radius: 6px; padding: 0.35rem 0.5rem !important; justify-content: center; }
.st-key-navbar { padding-left: 1.5rem !important; padding-right: 1.5rem !important; }
.st-key-navbar a p { color: #FFFFFF !important; font-weight: 600; font-size: 0.95rem; margin: 0; white-space: nowrap; overflow: visible !important; text-overflow: clip !important; }
.st-key-navbar a:hover { background: rgba(255,255,255,0.16); }
.st-key-navbar a[aria-current="page"] { background: rgba(255,255,255,0.26); }
.st-key-navbar img { height: 34px; }
.st-key-navbar [data-testid="stHorizontalBlock"] { gap: 0.2rem; }

/* footer */
.st-key-sitefooter { background: #26453E; margin-top: 3rem; padding-top: 2.6rem; padding-bottom: 1.4rem; border-top: 5px solid #D49A48; }
.st-key-sitefooter a { color: #E7EFEA !important; padding-left: 0 !important; }
.st-key-sitefooter a p { color: #E7EFEA !important; font-size: 1rem; }
.st-key-sitefooter a:hover p { color: #FFFFFF !important; text-decoration: underline; }
.hl-footer-brand { font-weight: 700; font-size: 1.5rem; color: #FFFFFF; margin: 0 0 8px 0; }
.hl-footer-text { color: #C9D9D0; font-size: 1rem; line-height: 1.6; max-width: 420px; }
.hl-footer-head { font-weight: 700; font-size: 0.85rem; letter-spacing: 0.1em; text-transform: uppercase; color: #D49A48; margin: 0 0 8px 0; }
.hl-footer-base { margin-top: 26px; padding-top: 14px; border-top: 1px solid rgba(255,255,255,0.18); color: #A9BEB3; font-size: 0.85rem; }

/* hero (landing page) */
.st-key-hero { background: #315B52; padding-top: 4.2rem; padding-bottom: 3.6rem; }
.st-key-hero h1 { color: #FFFFFF; font-size: 3.1rem; line-height: 1.12; margin: 0 0 1rem 0; padding: 0; }
.st-key-hero .eyebrow { color: #DCE8E1; text-transform: uppercase; letter-spacing: 0.12em; font-size: 0.9rem; font-weight: 700; margin: 0 0 0.6rem 0; }
.st-key-hero .lead { color: #E7EFEA; font-size: 1.3rem; line-height: 1.6; margin: 0 0 1.4rem 0; max-width: 560px; }
.st-key-hero .rule { width: 56px; height: 4px; background: #D49A48; margin: 0 0 1rem 0; border-radius: 2px; }
.st-key-hero img { width: 100%; height: auto; }
.st-key-hero button { background: #D49A48 !important; border: none !important; }
.st-key-hero button p { color: #1D2A26 !important; font-weight: 700; font-size: 1.05rem; white-space: nowrap; }
.st-key-hero button { min-width: 11rem; }
.st-key-hero [data-testid="stBaseButton-secondary"] { background: transparent !important; border: 2px solid #DCE8E1 !important; }
.st-key-hero [data-testid="stBaseButton-secondary"] p { color: #FFFFFF !important; }

/* content bands */
[class*="st-key-band_"] { padding-top: 3.6rem; padding-bottom: 3.6rem; }
.st-key-band_white { background: #FFFFFF; }
[class*="st-key-band_sage"] { background: #DCE8E1; }
[class*="st-key-band_cream"] { background: #F5F4EF; }
[class*="st-key-band_green"] { background: #315B52; }
[class*="st-key-band_green"] .hl-h2, [class*="st-key-band_green"] .hl-kicker { color: #FFFFFF; }
[class*="st-key-band_green"] .hl-sub { color: #DCE8E1; }
[class*="st-key-band_green"] a p { color: #FFFFFF !important; font-weight: 600; }
[class*="st-key-band_green"] button { background: #D49A48 !important; border: none !important; }
[class*="st-key-band_green"] button p { color: #1D2A26 !important; font-weight: 700; font-size: 1.05rem; white-space: nowrap; }
[class*="st-key-band_amber"] { background: #D49A48; }
[class*="st-key-band_amber"] .hl-h2 { color: #1D2A26; }
[class*="st-key-band_amber"] .hl-sub { color: #2F2A1F; }
[class*="st-key-band_amber"] button { background: #26453E !important; border: none !important; }
[class*="st-key-band_amber"] button p { color: #FFFFFF !important; font-weight: 700; font-size: 1.05rem; }

.hl-kicker { color: #315B52; font-size: 0.92rem; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; margin: 0 0 0.4rem 0; }
.hl-h2 { font-size: 2.3rem; font-weight: 800; color: #202A27; margin: 0 0 0.8rem 0; line-height: 1.18; letter-spacing: -0.02em; }
.hl-sub { font-size: 1.2rem; line-height: 1.65; color: #36443F; margin: 0 0 1.2rem 0; max-width: 760px; }
.hl-grid { display: grid; gap: 1.4rem; margin-top: 1.4rem; }
.hl-grid.c3 { grid-template-columns: repeat(3, 1fr); } .hl-grid.c4 { grid-template-columns: repeat(4, 1fr); } .hl-grid.c5 { grid-template-columns: repeat(5, 1fr); }
@media (max-width: 1000px) { .hl-grid.c3, .hl-grid.c4, .hl-grid.c5 { grid-template-columns: 1fr 1fr; } }
@media (max-width: 640px) { .hl-grid.c3, .hl-grid.c4, .hl-grid.c5 { grid-template-columns: 1fr; } }
.hl-tile { background: #FFFFFF; border-radius: 10px; padding: 1.7rem 1.5rem; border-top: 5px solid #315B52; box-shadow: 0 3px 14px rgba(32,42,39,0.14); }
.hl-tile.dark { background: #315B52; border-top-color: #D49A48; box-shadow: 0 3px 14px rgba(32,42,39,0.25); }
.hl-tile.dark h4 { color: #FFFFFF; } .hl-tile.dark p { color: #E1ECE6; }
.hl-tile.amber { border-top-color: #D49A48; }
.hl-tile img { margin-bottom: 1rem; }
.hl-tile h4 { font-size: 1.4rem; font-weight: 750; margin: 0 0 0.5rem 0; line-height: 1.25; overflow-wrap: normal; word-break: normal; hyphens: none; }
.hl-tile.step { min-height: 290px; }
.hl-tile.step h4 { font-size: 1.25rem; }
.hl-tile.step p { font-size: 1rem; }
.hl-tile p { font-size: 1.08rem; line-height: 1.6; color: #36443F; margin: 0; }
.hl-step-n { display: inline-block; width: 46px; height: 46px; line-height: 46px; text-align: center; border-radius: 50%; background: #D49A48;
  color: #1D2A26; font-size: 1.4rem; font-weight: 800; margin-bottom: 0.9rem; }
.hl-kpis { display: grid; grid-template-columns: repeat(5, 1fr); gap: 1rem; margin: 0.4rem 0 1.4rem 0; }
@media (max-width: 900px) { .hl-kpis { grid-template-columns: 1fr 1fr; } }
.hl-kpi { background: #315B52; border-radius: 10px; padding: 1.2rem 1.3rem; border-bottom: 5px solid #D49A48; }
.hl-kpi .v { color: #FFFFFF; font-size: 2.7rem; font-weight: 800; line-height: 1.05; }
.hl-kpi .l { color: #DCE8E1; font-size: 1rem; font-weight: 600; margin-top: 4px; }
.hl-img { width: 100%; border-radius: 10px; display: block; }
.hl-list-row { display: flex; gap: 1.1rem; align-items: center; margin: 0 0 1.2rem 0; }
.hl-list-row b { font-size: 1.2rem; display: block; color: #202A27; } .hl-list-row span { font-size: 1.02rem; color: #4A5A54; }
.hl-chip-note { display: inline-block; background: #DCE8E1; border-radius: 20px; padding: 3px 14px; font-size: 0.92rem; color: #26453E; margin: 0 8px 6px 0; font-weight: 600; }

/* inner page banner */
.hl-pagehero { background: #DCE8E1; display: flex; align-items: center; justify-content: space-between; gap: 2rem; padding-top: 2.4rem; padding-bottom: 2.4rem; }
.hl-pagehero .kick { color: #315B52; font-size: 0.9rem; font-weight: 800; letter-spacing: 0.12em; text-transform: uppercase; margin: 0 0 6px 0; }
.hl-pagehero h1 { font-size: 2.5rem; font-weight: 800; margin: 0 0 8px 0; padding: 0; line-height: 1.12; }
.hl-pagehero p.lead { margin: 0; color: #2F3E39; font-size: 1.15rem; line-height: 1.6; max-width: 680px; }
.hl-pagehero img { height: 150px; width: auto; flex-shrink: 0; }
@media (max-width: 800px) { .hl-pagehero img { display: none; } }
.hl-pageplain h1 { font-size: 2.3rem; margin: 1.4rem 0 0.2rem 0; }

.hl-topbar { display: none; }
.hl-title { font-size: 1.65rem; font-weight: 700; margin: 0; line-height: 1.2; color: #202A27; }
.hl-desc { color: #5A6A64; margin: 2px 0 0 0; font-size: 1rem; }
.hl-section { font-size: 1.35rem; font-weight: 700; color: #202A27; margin: 28px 0 10px 0; padding-bottom: 6px; border-bottom: 3px solid #DCE8E1; }
.hl-snippet { background: #FFFFFF; border-left: 4px solid #315B52; padding: 10px 14px; margin: 8px 0; font-size: 0.98rem; color: #202A27; border-radius: 0 6px 6px 0; }
.hl-snippet .meta { color: #5A6A64; font-size: 0.78rem; margin-bottom: 3px; text-transform: uppercase; letter-spacing: 0.04em; }
.hl-ai { background: #FBF3E4; border-left: 4px solid #D49A48; padding: 10px 14px; margin: 8px 0; font-size: 0.98rem; border-radius: 0 6px 6px 0; }
.hl-empty { text-align: center; padding: 30px 10px 16px 10px; }
.hl-empty img { width: 240px; }
.hl-empty h3 { margin: 10px 0 2px 0; font-size: 1.5rem; }
.hl-empty p { color: #5A6A64; margin: 0 0 8px 0; font-size: 1.05rem; }
.hl-pill { display: inline-block; padding: 2px 10px; margin: 0 4px 4px 0; border-radius: 12px; font-size: 0.88rem; border: 1px solid #B9CCC2; background: #FFFFFF; }
.hl-pill.ok { background: #DCE8E1; border-color: #9DBBAC; }
.hl-pill.part { background: #FBF3E4; border-color: #D49A48; }
.hl-pill.miss { background: #FFFFFF; border-color: #C8B5B5; color: #7B4A4A; }
.block-container > div:last-child { margin-bottom: 0; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def asset_uri(name: str) -> str:
    data = (config.BASE_DIR / "assets" / name).read_bytes()
    return "data:image/svg+xml;base64," + base64.b64encode(data).decode()


PAGE_INFO = {
    "jobs": (1, "Define the role", "Describe what you are hiring for. The required and preferred skills you list here are what every candidate is compared against.", "screening", "Next: upload resumes"),
    "screening": (2, "Bring in resumes", "Upload resumes, check what was extracted, fix anything wrong and save. A candidate only appears in the system once you press Save, and must be linked to a job to be ranked.", "matching", "Next: see the ranking"),
    "candidates": (None, "Review people", "Search everyone you have saved, correct their details, read their resume and see the evidence behind each match.", "matching", "Next: compare for a job"),
    "matching": (3, "Compare and decide", "Pick a job to see its candidates ranked with the reasons. Shortlisting is your decision, and it is recorded with a reason.", "interviews", "Next: schedule interviews"),
    "interviews": (4, "Book and record", "Schedule interviews for shortlisted candidates. The calendar refuses double bookings. Save structured feedback after each interview.", "reports", "Next: view reports"),
    "reports": (5, "Report and export", "A job-wise summary of every candidate, built from the database. Download it as CSV.", None, ""),
    "agents": (None, "See how the agents work", "Every message between the AI agents is logged here, along with the MCP servers and the search index they rely on.", None, ""),
    "settings": (None, "Configure", "Scoring weights, the status of the connected services, and housekeeping.", None, ""),
}


def top_bar(section: str, page: str, demo_present: bool = False) -> None:
    """Kept for compatibility. The page banner now carries the title, so nothing extra is drawn."""
    return None


def photo_uri(name: str) -> Optional[str]:
    """Optional real photo: if assets/photos/<name> exists it is used instead of the illustration."""
    path = config.BASE_DIR / "assets" / "photos" / name
    if not path.exists():
        return None
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


NAV_ITEMS = [("overview", "Overview"), ("jobs", "Jobs"), ("candidates", "Candidates"), ("screening", "Screening"),
             ("matching", "Rankings"), ("interviews", "Interviews"), ("reports", "Reports"), ("agents", "Agents"),
             ("settings", "Settings")]


def navbar() -> None:
    """Full-width coloured navigation bar shown on every page."""
    from ui.nav import PAGES

    with st.container(key="navbar"):
        cols = st.columns([1.5, 1.2, 0.9, 1.4, 1.4, 1.2, 1.4, 1.1, 1.1, 1.2], vertical_alignment="center")
        cols[0].markdown(f'<img src="{asset_uri("logo_light.svg")}" alt="{config.APP_NAME}"/>', unsafe_allow_html=True)
        for col, (key, label) in zip(cols[1:], NAV_ITEMS):
            col.page_link(PAGES[key], label=label)


def page_header(section: str, title: str, description: str, action_label: Optional[str] = None,
                action_key: Optional[str] = None, banner_key: Optional[str] = None) -> bool:
    """Illustrated page banner with title and purpose, then the next-step link and at most one primary action."""
    from ui.nav import PAGES

    nxt, nxt_label = None, ""
    if banner_key and banner_key in PAGE_INFO:
        step, head, text, nxt, nxt_label = PAGE_INFO[banner_key]
        kick = f"Step {step} of 5 &nbsp;|&nbsp; {html.escape(head)}" if step else html.escape(head)
        art = {"agents": "screening", "settings": "reports"}.get(banner_key, banner_key)
        st.markdown(
            f'<div class="hl-pagehero"><div><p class="kick">{kick}</p><h1>{html.escape(title)}</h1>'
            f'<p class="lead">{html.escape(text)}</p></div><img src="{asset_uri(f"banner_{art}.svg")}" alt=""/></div>',
            unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="hl-pageplain"><h1>{html.escape(title)}</h1><p class="hl-desc">{html.escape(description)}</p></div>',
                    unsafe_allow_html=True)
    left, right = st.columns([4, 1.5], vertical_alignment="center")
    with left:
        if nxt and nxt in PAGES:
            st.page_link(PAGES[nxt], label=nxt_label, icon=":material/arrow_forward:")
    clicked = False
    if action_label:
        with right:
            clicked = st.button(action_label, type="primary", key=action_key, width="stretch")
    st.write("")
    return clicked


def section(title: str) -> None:
    st.markdown(f'<div class="hl-section">{html.escape(title)}</div>', unsafe_allow_html=True)


def footer() -> None:
    """Full-width coloured site footer with working links to every page."""
    from ui.nav import PAGES

    with st.container(key="sitefooter"):
        c0, c1, c2, c3 = st.columns([2.4, 1, 1, 1], gap="large")
        with c0:
            st.markdown(f'<div class="hl-footer-brand">{config.APP_NAME}</div><div class="hl-footer-text">'
                        "An AI-assisted recruitment workspace. It reads resumes, compares candidates with a job, explains every score "
                        "and books interviews without clashes. The recruiter makes every decision.</div>", unsafe_allow_html=True)
        cols = [(c1, "Workspace", [("overview", "Overview"), ("jobs", "Jobs"), ("candidates", "Candidates")]),
                (c2, "Hiring", [("screening", "Resume Screening"), ("matching", "Matching and Rankings"), ("interviews", "Interviews")]),
                (c3, "Insights", [("reports", "Reports"), ("agents", "Agent Activity"), ("settings", "Settings")])]
        for col, head, links in cols:
            with col:
                st.markdown(f'<div class="hl-footer-head">{head}</div>', unsafe_allow_html=True)
                for key, label in links:
                    if key in PAGES:
                        st.page_link(PAGES[key], label=label)
        st.markdown(f'<div class="hl-footer-base">{config.APP_NAME} {config.APP_VERSION} &nbsp;|&nbsp; Decision-support software. '
                    "Scores explain evidence; they never reject anyone. Resumes contain personal data: handle them accordingly.</div>",
                    unsafe_allow_html=True)


def kpi_row(items: list[tuple[str, int | str, str]]) -> None:
    tiles = "".join(f'<div class="hl-kpi" title="{html.escape(h)}"><div class="v">{v}</div><div class="l">{html.escape(l)}</div></div>'
                    for l, v, h in items)
    st.markdown(f'<div class="hl-kpis">{tiles}</div>', unsafe_allow_html=True)


def empty_state(title: str, text: str) -> None:
    st.markdown(
        f'<div class="hl-empty"><img src="{asset_uri("empty.svg")}" alt=""/><h3>{html.escape(title)}</h3>'
        f"<p>{html.escape(text)}</p></div>",
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> None:
    st.badge(config.STATUS_LABEL.get(status, status), color=config.STATUS_BADGE_COLOR.get(status, "gray"))


def pct(v) -> str:
    return "Unknown" if v is None else f"{v * 100:.0f}%"


def fmt_dt(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y, %H:%M")


def fmt_date(iso: str) -> str:
    return datetime.fromisoformat(iso[:10]).strftime("%d/%m/%Y")


def df_view(df: pd.DataFrame, key: str, selectable: bool = True, height: Optional[int] = None):
    """Consistent table. Returns the selected row index or None."""
    extra = {"height": height} if height else {}
    if selectable:
        event = st.dataframe(df, hide_index=True, width="stretch", on_select="rerun",
                             selection_mode="single-row", key=key, **extra)
        rows = event.selection.rows if event and event.selection else []
        return rows[0] if rows else None
    st.dataframe(df, hide_index=True, width="stretch", **extra)
    return None


def pills(items: list[dict], kind: str) -> str:
    if not items:
        return '<span style="color:#6B7A74">None</span>'
    return "".join(f'<span class="hl-pill {kind}" title="{html.escape(i["how"])}">{html.escape(i["skill"])}</span>' for i in items)


def snippet_html(snippet: dict) -> str:
    where = snippet.get("section", "") or "resume"
    if snippet.get("page"):
        where += f" , page {snippet['page']}"
    if snippet.get("via") and snippet["via"] != "keyword":
        where += f" , {snippet['via']}"
    return (f'<div class="hl-snippet"><div class="meta">{html.escape(where)} , chunk {snippet.get("chunk_index", 0)}</div>'
            f'{html.escape(snippet["text"])}</div>')


def render_match(result: dict) -> None:
    """Explainable score breakdown. Components, skills, experience and the plain-language reason."""
    c1, c2, c3 = st.columns(3)
    c1.metric("Overall match", pct(result["total"]), help="Weighted combination of the components below.")
    c2.metric("Job fit", pct(result["job_fit"]), help="Skills and experience only. Completeness is excluded.")
    c3.metric("Profile completeness", pct(result["completeness"]), help="How much of the profile was found. Separate from suitability.")

    rows = []
    for c in result["components"]:
        rows.append({
            "Component": c["label"],
            "Configured weight": f"{c['configured_weight'] * 100:.0f}%",
            "Weight applied": f"{c['effective_weight'] * 100:.0f}%" if c["score"] is not None else "Excluded (no data)",
            "Score": pct(c["score"]),
            "Contribution (points)": "-" if c["contribution"] is None else f"{c['contribution'] * 100:.1f}",
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    st.markdown("**Required skills**")
    a, b, c = st.columns(3)
    a.markdown("Matched<br>" + pills(result["required"]["matched"], "ok"), unsafe_allow_html=True)
    b.markdown("Partially matched<br>" + pills(result["required"]["partial"], "part"), unsafe_allow_html=True)
    c.markdown("Missing or no evidence<br>" + pills(result["required"]["missing"], "miss"), unsafe_allow_html=True)
    if result["preferred"]["matched"] or result["preferred"]["partial"] or result["preferred"]["missing"]:
        st.markdown("**Preferred skills**")
        a, b, c = st.columns(3)
        a.markdown("Matched<br>" + pills(result["preferred"]["matched"], "ok"), unsafe_allow_html=True)
        b.markdown("Partially matched<br>" + pills(result["preferred"]["partial"], "part"), unsafe_allow_html=True)
        c.markdown("Missing or no evidence<br>" + pills(result["preferred"]["missing"], "miss"), unsafe_allow_html=True)
    exp = result["experience"]
    st.markdown(f"**Experience.** {exp['note']} Source: {exp.get('source', 'unknown')}.")
    with st.expander("How this score was calculated", expanded=False):
        st.text(result["explanation"])
    if result["review_needed"]:
        for reason in result["review_reasons"]:
            st.warning(reason, icon=":material/rule:")
