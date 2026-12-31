"""Resume Screening Agent: parse a resume through the Resume Parser MCP and hand the saved profile to matching."""
from __future__ import annotations

import base64
import os

from agents.base import BaseAgent
from core.a2a import AgentCard


class ResumeScreeningAgent(BaseAgent):
    card = AgentCard(
        name="resume_screening", title="Resume Screening Agent",
        description="Extracts text and a profile from each resume and sends reviewed profiles to the Job Matching Agent.",
        accepts=[], tools=["resume_parser.extract_resume_text", "resume_parser.parse_resume_text", "ats.find_candidate_by_email"])

    def screen(self, file_name: str, data: bytes) -> dict:
        """Never raises: a failed file returns a draft with status 'failed' so other files continue."""
        draft = {
            "file_name": file_name, "size_bytes": len(data or b""), "status": "failed", "error": "",
            "warnings": [], "profile": None, "text": "", "pages": [], "page_count": None,
            "file_type": "", "existing_candidate": None,
        }
        try:
            ex = self.parser("extract_resume_text", file_name=os.path.basename(file_name),
                             content_base64=base64.b64encode(data or b"").decode())
            draft.update(status=ex["status"], error=ex["error"], warnings=ex["warnings"], text=ex["text"],
                         pages=ex["pages"], page_count=ex["page_count"], file_type=ex["file_type"])
            if ex["status"] != "complete":
                return draft
            profile = self.parser("parse_resume_text", text=ex["text"])["profile"]
            draft["profile"] = profile
            if profile["email"]:
                existing = self.ats("find_candidate_by_email", email=profile["email"])["candidate"]
                if existing:
                    draft["existing_candidate"] = {"id": existing["id"], "name": existing["name"]}
            draft["status"] = "review_required"  # a human looks before anything is saved
        except Exception as exc:  # defensive: one bad file must not stop the batch
            self.log.exception("screening failed")
            draft.update(status="failed", error=f"Unexpected error while reading this file ({type(exc).__name__}).")
        return draft

    def hand_off(self, candidate_id: str, application_id: str, job_id: str) -> dict:
        """A2A: send the recruiter-reviewed, saved profile to the Job Matching Agent."""
        return self.bus.send(self.name, "job_matching", "shortlisted_profile",
                             {"candidate_id": candidate_id, "application_id": application_id, "job_id": job_id})
