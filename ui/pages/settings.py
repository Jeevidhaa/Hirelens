"""Settings: status, AI configuration (never shows keys), scoring weights, demo data."""
from __future__ import annotations

import streamlit as st

import config
from services import ai, extraction
from ui import components as ui
from ui.state import get_orch


def render() -> None:
    o = get_orch()
    ui.page_header("Insights", "Settings", "Configuration status and scoring weights.", banner_key="settings")
    ui.section("Application")
    counts = o.repo.counts()
    a, b = st.columns(2)
    a.markdown(f"**Version** {config.APP_VERSION}  \n**Database** SQLite, file `{o.db_path.name}`  \n"
               f"**Max upload size** {config.MAX_FILE_MB} MB  \n**Allowed types** PDF, DOCX, TXT")
    b.markdown(f"**PDF extraction** {'PyMuPDF available' if extraction.pymupdf else 'PyMuPDF missing'}  \n"
               f"**DOCX extraction** {'python-docx available' if extraction.python_docx else 'python-docx missing'}  \n"
               "**OCR for scanned PDFs** Not implemented  \n"
               f"**Evidence retrieval** {o.index.label}  \n"
               f"**Tool servers** {'MCP, ' + str(len(o.gateway.describe()['servers'])) + ' servers' if o.gateway.mode == 'mcp' else 'direct mode'}")
    ui.section("AI configuration")
    st.markdown(f"**Gemini key** {'configured' if ai.is_configured() else 'not set'}  \n"
                f"**Gemini package** {'installed' if ai.sdk_available() else 'not installed'}  \n**Model** {config.GEMINI_MODEL}")
    st.caption("AI is optional. Without it, upload, parsing, scoring, evidence and scheduling all work. "
               "Keys are read from the .env file and are never displayed.")

    ui.section("Scoring weights")
    cur = o.matching.weights()
    with st.form("weights", border=False):
        vals = {k: st.slider(config.WEIGHT_LABELS[k], 0, 100, int(round(cur[k] * 100)), 5) for k in config.DEFAULT_WEIGHTS}
        c1, c2 = st.columns(2)
        save = c1.form_submit_button("Save weights", type="primary")
        reset = c2.form_submit_button("Reset to defaults")
    if save:
        if sum(vals.values()) == 0:
            st.error("At least one weight must be above zero.")
        else:
            o.update_weights(vals)
            for j in o.repo.list_jobs():
                o.rank_job(j["id"], recompute=True)
            st.success("Weights saved (normalised to 100%) and all scores recalculated.")
    if reset:
        o.update_weights(config.DEFAULT_WEIGHTS)
        for j in o.repo.list_jobs():
            o.rank_job(j["id"], recompute=True)
        st.success("Defaults restored and scores recalculated.")
        st.rerun()

    if counts["demo_records"]:
        ui.section("Sample records")
        st.warning(f"The database contains {counts['demo_records']} synthetic sample record(s) from earlier testing. "
                   "They are hidden from Reports. Remove them here if you do not want them in lists.", icon=":material/science:")
        confirm = st.checkbox("I understand this deletes only the sample records")
        if st.button("Delete sample records", disabled=not confirm, icon=":material/delete:"):
            out = o.delete_demo_data()
            st.success(f"Deleted {out['candidates']} sample candidates and {out['jobs']} sample jobs. Your own data was not touched.")
            st.rerun()
    ui.footer()
