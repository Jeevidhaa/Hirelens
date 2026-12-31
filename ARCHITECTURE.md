# Architecture

```
Streamlit pages (ui/pages)  ->  RecruitmentOrchestrator (orchestrator.py)  ->  agents  ->  services  ->  Repository (SQLite)
```

- UI pages hold no business logic. They call the orchestrator or read the repository.
- Resume flow: ResumeScreeningAgent (extract and parse into a draft) -> recruiter edits -> save (candidate, resume, chunks, application)
  -> JobMatchingAgent (score and explain) -> CandidateRankingAgent (sort and rationale).
- Interview flow: InterviewCoordinationAgent checks recruiter approval (shortlisted), overlaps for the interviewer and the candidate,
  then writes the booking. Feedback marks the interview completed.
- SQLite is the source of truth (schema in database/db.py). Streamlit session state only holds temporary form state.
- Scoring is pure functions in services/matching.py. Retrieval is in services/retrieval.py.
- Statuses: new, under review, shortlisted, interview scheduled, interviewed, selected, not progressed. Only recruiter actions
  make hiring-relevant changes; the system only moves new to under review after scoring, and the interview steps after booking
  and feedback. Every change is stored in status_history with a reason.
