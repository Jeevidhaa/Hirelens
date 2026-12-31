"""Reports: job-wise evaluation summary from SQLite, with CSV export."""
from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

import config
from services import reports
from ui import components as ui
from ui.state import get_orch


def render() -> None:
    o = get_orch()
    ui.page_header("Insights", "Reports", "Job-wise candidate evaluation. Every figure comes from the database.", banner_key="reports")
    jobs = {j["id"]: j["title"] for j in o.repo.list_jobs()}
    c1, c2, c3 = st.columns([2, 2, 2])
    job_id = c1.selectbox("Job", [None, *jobs], format_func=lambda x: "All jobs" if x is None else jobs[x])
    statuses = c2.multiselect("Application status", [k for k, _ in config.PIPELINE_STATUSES], format_func=config.STATUS_LABEL.get,
                              placeholder="All statuses")
    rng = c3.date_input("Applied between", value=(date.today() - timedelta(days=365), date.today()))
    d_from, d_to = (rng[0], rng[1]) if isinstance(rng, (tuple, list)) and len(rng) == 2 else (None, None)

    df = reports.build_report(o.repo, job_id, statuses or None, d_from, d_to, include_demo=False)
    active = [f"Job: {jobs[job_id] if job_id else 'All'}",
              "Status: " + (", ".join(config.STATUS_LABEL[s] for s in statuses) if statuses else "All"),
              f"Dates: {d_from or 'any'} to {d_to or 'any'}"]
    st.caption("Active filters. " + " | ".join(active))
    if df.empty:
        ui.empty_state("No records match", "Change the filters, or add candidates and applications first.")
        ui.footer()
        return
    ui.section("Summary by job")
    st.dataframe(reports.job_summary(df), hide_index=True, width="stretch")
    ui.section("Candidate evaluation")
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("Download CSV", reports.to_csv(df), file_name=f"hirelens_report_{date.today().isoformat()}.csv",
                       mime="text/csv", type="primary", icon=":material/download:")
    ui.footer()
