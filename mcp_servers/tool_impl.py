"""Tool implementations shared by the three MCP servers and by the in-process fallback gateway.

Every function takes a Repository first and returns a JSON-serialisable dict with an "ok" flag.
Keeping the logic here means the MCP server wrappers stay thin and the same code is tested both ways.
"""
from __future__ import annotations

import base64
import json
from datetime import datetime

from database.repository import DuplicateApplication, DuplicateEmail
from services import extraction, parsing
from services import interviews as rules


def _j(value):
    return json.loads(value) if isinstance(value, str) else value


def _err(message: str, **extra) -> dict:
    return {"ok": False, "error": message, **extra}


# ------------------------------------------------------------ Resume Parser
def extract_resume_text(repo, file_name: str, content_base64: str) -> dict:
    try:
        data = base64.b64decode(content_base64)
    except Exception:
        return _err("content_base64 is not valid base64")
    ex = extraction.extract(file_name, data)
    return {"ok": ex.status == "complete", "status": ex.status, "text": ex.text, "pages": ex.pages,
            "page_count": ex.page_count, "warnings": ex.warnings, "error": ex.error, "file_type": ex.file_type}


def parse_resume_text(repo, text: str) -> dict:
    return {"ok": True, "profile": parsing.parse_resume(text)}


# ---------------------------------------------------------------------- ATS
def find_candidate_by_email(repo, email: str) -> dict:
    c = repo.find_candidate_by_email(email)
    return {"ok": True, "candidate": c}


def get_job(repo, job_id: str) -> dict:
    j = repo.get_job(job_id)
    return {"ok": True, "job": j} if j else _err("job not found")


def get_candidate(repo, candidate_id: str) -> dict:
    c = repo.get_candidate(candidate_id)
    return {"ok": True, "candidate": c} if c else _err("candidate not found")


def get_resume_text(repo, candidate_id: str) -> dict:
    r = repo.list_resumes(candidate_id)
    return {"ok": True, "text": r[0]["text"] if r else ""}


def get_application(repo, application_id: str) -> dict:
    a = repo.get_application(application_id)
    return {"ok": True, "application": a} if a else _err("application not found")


def list_applications(repo, job_id: str = "", candidate_id: str = "", status: str = "") -> dict:
    return {"ok": True, "applications": repo.list_applications(job_id or None, candidate_id or None, status or None)}


def create_candidate(repo, profile_json, is_demo: bool = False) -> dict:
    try:
        return {"ok": True, "candidate_id": repo.create_candidate(_j(profile_json), is_demo=is_demo)}
    except DuplicateEmail:
        return _err("duplicate_email")


def update_candidate(repo, candidate_id: str, profile_json) -> dict:
    try:
        repo.update_candidate(candidate_id, _j(profile_json))
        return {"ok": True}
    except DuplicateEmail:
        return _err("duplicate_email")


def add_resume(repo, candidate_id: str, meta_json) -> dict:
    return {"ok": True, "resume_id": repo.add_resume(candidate_id, _j(meta_json))}


def create_application(repo, candidate_id: str, job_id: str) -> dict:
    try:
        return {"ok": True, "application_id": repo.create_application(candidate_id, job_id)}
    except DuplicateApplication:
        existing = repo.find_application(candidate_id, job_id)
        return _err("duplicate_application", application_id=existing["id"] if existing else None)


def update_application_status(repo, application_id: str, new_status: str, reason: str, actor: str = "recruiter") -> dict:
    try:
        repo.set_status(application_id, new_status, reason, actor)
        return {"ok": True}
    except KeyError:
        return _err("application not found")


def save_match_result(repo, application_id: str, result_json) -> dict:
    repo.save_match(application_id, _j(result_json))
    return {"ok": True}


def get_match_result(repo, application_id: str) -> dict:
    return {"ok": True, "result": repo.get_match(application_id)}


def save_feedback(repo, interview_id: str, feedback_json) -> dict:
    return {"ok": True, "feedback_id": repo.add_feedback(interview_id, _j(feedback_json))}


# ----------------------------------------------------------------- Calendar
def _conflicts(repo, interviewer: str, candidate_id: str, start: datetime, minutes: int, ignore_id: str) -> tuple[list, list]:
    iv = rules.find_conflicts(repo.list_interviews(interviewer=interviewer.strip()), start, minutes, ignore_id or None)
    cd = rules.find_conflicts(repo.list_interviews(candidate_id=candidate_id), start, minutes, ignore_id or None) if candidate_id else []
    return iv, cd


def check_availability(repo, interviewer: str, start_iso: str, duration_minutes: int,
                       candidate_id: str = "", ignore_interview_id: str = "") -> dict:
    iv, cd = _conflicts(repo, interviewer, candidate_id, datetime.fromisoformat(start_iso), duration_minutes, ignore_interview_id)
    return {"ok": True, "available": not iv and not cd, "interviewer_conflicts": iv, "candidate_conflicts": cd}


def suggest_slots(repo, interviewer: str, day_iso: str, duration_minutes: int) -> dict:
    day = datetime.fromisoformat(day_iso)
    booked = [i for i in repo.list_interviews(interviewer=interviewer.strip()) if i["start_time"][:10] == day.date().isoformat()]
    return {"ok": True, "slots": [s.isoformat() for s in rules.suggest_slots(booked, day, duration_minutes)]}


def _conflict_message(interviewer: str, iv: list, cd: list) -> str:
    if iv:
        c = iv[0]
        when = datetime.fromisoformat(c["start_time"]).strftime("%d %b %Y, %H:%M")
        return (f"{interviewer.strip()} already has an interview at {when} for {c['duration_minutes']} minutes "
                f"({c['candidate_name']}). Choose another time.")
    return "This candidate already has an interview that overlaps this time."


def book_interview(repo, application_id: str, interviewer: str, start_iso: str, duration_minutes: int,
                   mode: str, notes: str = "") -> dict:
    app = repo.get_application(application_id)
    if not app:
        return _err("application not found")
    iv, cd = _conflicts(repo, interviewer, app["candidate_id"], datetime.fromisoformat(start_iso), duration_minutes, "")
    if iv or cd:
        return _err(_conflict_message(interviewer, iv, cd), conflict=True)
    return {"ok": True, "interview_id": repo.create_interview(application_id, interviewer.strip(), start_iso, duration_minutes, mode, notes)}


def reschedule_interview(repo, interview_id: str, interviewer: str, start_iso: str, duration_minutes: int,
                         mode: str, notes: str = "") -> dict:
    iv_row = repo.get_interview(interview_id)
    if not iv_row:
        return _err("interview not found")
    iv, cd = _conflicts(repo, interviewer, iv_row["candidate_id"], datetime.fromisoformat(start_iso), duration_minutes, interview_id)
    if iv or cd:
        return _err(_conflict_message(interviewer, iv, cd), conflict=True)
    repo.update_interview(interview_id, interviewer=interviewer.strip(), start_time=start_iso,
                          duration_minutes=duration_minutes, mode=mode, notes=notes)
    return {"ok": True}


def cancel_interview(repo, interview_id: str) -> dict:
    if not repo.get_interview(interview_id):
        return _err("interview not found")
    repo.update_interview(interview_id, status="cancelled")
    return {"ok": True}


def complete_interview(repo, interview_id: str) -> dict:
    repo.update_interview(interview_id, status="completed")
    return {"ok": True}


def get_interview(repo, interview_id: str) -> dict:
    iv = repo.get_interview(interview_id)
    return {"ok": True, "interview": iv} if iv else _err("interview not found")


def list_interviews(repo, interviewer: str = "", candidate_id: str = "", status: str = "") -> dict:
    return {"ok": True, "interviews": repo.list_interviews(candidate_id or None, interviewer or None, status or None)}


TOOLS = {
    "resume_parser": {f.__name__: f for f in (extract_resume_text, parse_resume_text)},
    "ats": {f.__name__: f for f in (
        find_candidate_by_email, get_job, get_candidate, get_resume_text, get_application, list_applications,
        create_candidate, update_candidate, add_resume, create_application, update_application_status,
        save_match_result, get_match_result, save_feedback)},
    "calendar": {f.__name__: f for f in (
        check_availability, suggest_slots, book_interview, reschedule_interview, cancel_interview,
        complete_interview, list_interviews, get_interview)},
}
