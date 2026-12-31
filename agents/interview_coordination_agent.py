"""Interview Coordination Agent: schedule, reschedule, cancel and record feedback via the Calendar MCP."""
from __future__ import annotations

import json
from datetime import datetime

from agents.base import BaseAgent
from core.a2a import AgentCard
from services import interviews as rules

SCHEDULABLE = {"shortlisted", "interview"}


class InterviewCoordinationAgent(BaseAgent):
    card = AgentCard(
        name="interview_coordination", title="Interview Coordination Agent",
        description="Books interviews after recruiter approval, blocks overlaps, and stores structured feedback.",
        accepts=["shortlist_approved"],
        tools=["calendar.check_availability", "calendar.book_interview", "calendar.reschedule_interview",
               "calendar.cancel_interview", "calendar.suggest_slots", "ats.update_application_status", "ats.save_feedback"])

    def handle(self, kind: str, payload: dict, task_id: str) -> dict:
        return {"summary": "Recruiter approved the shortlist. Candidate is ready to be scheduled."}

    @staticmethod
    def _basic_errors(interviewer: str, minutes: int) -> list[str]:
        errors = []
        if not (interviewer or "").strip():
            errors.append("Interviewer name is required.")
        if not 15 <= minutes <= 240:
            errors.append("Duration must be between 15 and 240 minutes.")
        return errors

    def schedule(self, application_id: str, interviewer: str, start: datetime, minutes: int,
                 mode: str, notes: str = "") -> tuple[str | None, list[str]]:
        res = self.ats("get_application", application_id=application_id)
        if not res["ok"]:
            return None, ["Application not found."]
        app = res["application"]
        if app["status"] not in SCHEDULABLE:
            return None, ["Shortlist this candidate first. Interviews are only scheduled after recruiter approval."]
        errors = self._basic_errors(interviewer, minutes)
        if errors:
            return None, errors
        booked = self.calendar("book_interview", application_id=application_id, interviewer=interviewer.strip(),
                               start_iso=start.isoformat(), duration_minutes=minutes, mode=mode, notes=notes)
        if not booked["ok"]:
            return None, [booked["error"]]
        if app["status"] == "shortlisted":
            self.ats("update_application_status", application_id=application_id, new_status="interview",
                     reason="Interview scheduled by recruiter", actor="system")
        self.repo.log_activity(f"Interview scheduled: {app['candidate_name']} with {interviewer.strip()}")
        return booked["interview_id"], []

    def reschedule(self, interview_id: str, interviewer: str, start: datetime, minutes: int,
                   mode: str, notes: str = "") -> list[str]:
        got = self.calendar("get_interview", interview_id=interview_id)
        if not got["ok"]:
            return ["Interview not found."]
        iv = got["interview"]
        if iv["status"] != "scheduled":
            return ["Only scheduled interviews can be rescheduled."]
        errors = self._basic_errors(interviewer, minutes)
        if errors:
            return errors
        res = self.calendar("reschedule_interview", interview_id=interview_id, interviewer=interviewer.strip(),
                            start_iso=start.isoformat(), duration_minutes=minutes, mode=mode, notes=notes)
        if not res["ok"]:
            return [res["error"]]
        self.repo.log_activity(f"Interview rescheduled: {iv['candidate_name']}")
        return []

    def cancel(self, interview_id: str) -> list[str]:
        got = self.calendar("get_interview", interview_id=interview_id)
        if not got["ok"]:
            return ["Interview not found."]
        iv = got["interview"]
        if iv["status"] != "scheduled":
            return ["Only scheduled interviews can be cancelled."]
        self.calendar("cancel_interview", interview_id=interview_id)
        remaining = [i for i in self.calendar("list_interviews", candidate_id=iv["candidate_id"], status="scheduled")["interviews"]
                     if i["application_id"] == iv["application_id"]]
        app = self.ats("get_application", application_id=iv["application_id"])["application"]
        if not remaining and app["status"] == "interview":
            self.ats("update_application_status", application_id=iv["application_id"], new_status="shortlisted",
                     reason="Interview cancelled", actor="system")
        self.repo.log_activity(f"Interview cancelled: {iv['candidate_name']}")
        return []

    def record_feedback(self, interview_id: str, form: dict) -> list[str]:
        got = self.calendar("get_interview", interview_id=interview_id)
        if not got["ok"]:
            return ["Interview not found."]
        iv = got["interview"]
        if iv["status"] == "cancelled":
            return ["A cancelled interview cannot receive feedback."]
        if iv["feedback_count"]:
            return ["Feedback was already saved for this interview."]
        clean, errors = rules.validate_feedback(form)
        if errors:
            return errors
        self.ats("save_feedback", interview_id=interview_id, feedback_json=json.dumps(clean))
        self.calendar("complete_interview", interview_id=interview_id)
        app = self.ats("get_application", application_id=iv["application_id"])["application"]
        if app["status"] in {"interview", "shortlisted"}:
            self.ats("update_application_status", application_id=iv["application_id"], new_status="interviewed",
                     reason="Interview feedback recorded", actor="system")
        self.repo.log_activity(f"Feedback recorded: {iv['candidate_name']}")
        return []
