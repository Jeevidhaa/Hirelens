"""Deterministic orchestrator. The UI talks only to this class.

Sequence for a resume: screen (parse) -> recruiter review -> save -> match -> rank.
There is no message broker, so nothing can be lost or processed twice.
The recruiter approves every shortlist and every interview; no agent decides on its own.
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Optional

import config
from agents import (
    CandidateRankingAgent,
    InterviewCoordinationAgent,
    JobMatchingAgent,
    ResumeScreeningAgent,
)
from core.a2a import A2ABus
from database.repository import Repository
from mcp_servers.gateway import make_gateway
from services import retrieval, validation

VALID_STATUSES = {k for k, _ in config.PIPELINE_STATUSES}


class RecruitmentOrchestrator:
    def __init__(self, db_path=None, upload_dir=None, gateway: str = "auto"):
        self.db_path = Path(db_path or config.DB_PATH)
        self.upload_dir = Path(upload_dir or config.UPLOAD_DIR)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.repo = Repository(self.db_path)
        self.gateway, self.gateway_note = make_gateway(self.repo, gateway)
        self.bus = A2ABus(self.repo)
        self.screening = ResumeScreeningAgent(self.repo, self.gateway, self.bus)
        self.matching = JobMatchingAgent(self.repo, self.gateway, self.bus)
        self.ranking = CandidateRankingAgent(self.repo, self.gateway, self.bus, self.matching)
        self.interviews = InterviewCoordinationAgent(self.repo, self.gateway, self.bus)
        self.index = retrieval.VectorIndex.create(self.db_path.parent)

    # ---------------------------------------------------------------- jobs
    def _index_job(self, job_id: str, clean: dict) -> None:
        self.repo.replace_job_chunks(
            job_id, retrieval.chunk_job_description(clean["description"], clean["required_skills"], clean["preferred_skills"]))
        self.index.add_job(self.repo, job_id)

    def create_job(self, form: dict, is_demo: bool = False) -> tuple[Optional[str], list[str]]:
        clean, errors = validation.validate_job(form)
        if errors:
            return None, errors
        job_id = self.repo.create_job(clean, is_demo=is_demo)
        self._index_job(job_id, clean)
        return job_id, []

    def update_job(self, job_id: str, form: dict) -> list[str]:
        clean, errors = validation.validate_job(form)
        if errors:
            return errors
        self.repo.update_job(job_id, clean)
        self._index_job(job_id, clean)
        # Requirements changed, so stored scores for this job are stale. Recompute them.
        self.ranking.rank(job_id, recompute=True)
        return []

    def archive_job(self, job_id: str) -> None:
        self.repo.set_job_status(job_id, "archived")

    def reopen_job(self, job_id: str) -> None:
        self.repo.set_job_status(job_id, "active")

    # ----------------------------------------------------------- screening
    def screen_file(self, file_name: str, data: bytes) -> dict:
        return self.screening.screen(file_name, data)

    def save_screened(self, draft: dict, form: dict, data: bytes, job_ids: list[str],
                      is_demo: bool = False) -> dict:
        """Persist a reviewed draft. Returns {ok, errors, candidate_id, created, applications, notes}."""
        clean, errors = validation.validate_candidate(form)
        if errors:
            return {"ok": False, "errors": errors, "notes": []}
        notes: list[str] = []
        stored_name = f"{uuid.uuid4().hex}.{draft['file_type']}"
        stored_path = self.upload_dir / stored_name
        existing = self.gateway.call("ats", "find_candidate_by_email", email=clean["email"])["candidate"] if clean["email"] else None
        try:
            stored_path.write_bytes(data)
            if existing:
                candidate_id, created = existing["id"], False
                res = self.gateway.call("ats", "update_candidate", candidate_id=candidate_id, profile_json=json.dumps(clean))
                if not res["ok"]:
                    raise ValueError(res["error"])
                notes.append(f"A candidate with this email already exists ({existing['name']}). "
                             "The profile was updated and the resume added; no duplicate was created.")
            else:
                res = self.gateway.call("ats", "create_candidate", profile_json=json.dumps(clean), is_demo=is_demo)
                if not res["ok"]:
                    stored_path.unlink(missing_ok=True)
                    return {"ok": False, "errors": ["Another candidate already uses this email."], "notes": notes}
                candidate_id, created = res["candidate_id"], True
            resume_id = self.gateway.call("ats", "add_resume", candidate_id=candidate_id, meta_json=json.dumps({
                "file_name": os.path.basename(draft["file_name"]), "stored_name": stored_name,
                "file_type": draft["file_type"], "size_bytes": draft["size_bytes"], "text": draft["text"],
                "page_count": draft.get("page_count"), "warnings": draft.get("warnings", []),
            }))["resume_id"]
            chunks = retrieval.chunk_pages(draft["pages"] or [draft["text"]], paged=draft["file_type"] == "pdf")
            self.repo.replace_resume_chunks(resume_id, candidate_id, chunks)
            self.index.add_resume(self.repo, resume_id, candidate_id)
        except Exception:
            stored_path.unlink(missing_ok=True)
            raise

        applications = []
        for job_id in job_ids:
            made = self.gateway.call("ats", "create_application", candidate_id=candidate_id, job_id=job_id)
            if made["ok"]:
                app_id = made["application_id"]
            else:
                notes.append("This candidate already has an application for one of the selected jobs; it was kept as is.")
                app_id = made["application_id"]
            self._hand_off(candidate_id, app_id, job_id)
            applications.append(app_id)
        return {"ok": True, "errors": [], "candidate_id": candidate_id, "created": created,
                "applications": applications, "notes": notes}

    def _hand_off(self, candidate_id: str, application_id: str, job_id: str) -> None:
        """Screening -> Matching -> Ranking over the A2A bus. Then move new applications to 'under review'."""
        self.screening.hand_off(candidate_id, application_id, job_id)
        app = self.gateway.call("ats", "get_application", application_id=application_id)["application"]
        if app["status"] == "new":
            self.gateway.call("ats", "update_application_status", application_id=application_id, new_status="under_review",
                              reason="Scored against the job; awaiting recruiter review", actor="system")

    def update_candidate(self, candidate_id: str, form: dict) -> list[str]:
        clean, errors = validation.validate_candidate(form)
        if errors:
            return errors
        res = self.gateway.call("ats", "update_candidate", candidate_id=candidate_id, profile_json=json.dumps(clean))
        if not res["ok"]:
            return ["Another candidate already uses this email."]
        for app in self.repo.list_applications(candidate_id=candidate_id):
            self.matching.match_application(app["id"])
        return []

    def rescan_candidate(self, candidate_id: str) -> dict:
        """Re-read the stored resume text with the current parser and fill in work history and organisations.
        Existing recruiter edits to other fields are kept. Experience years is only filled if currently unknown."""
        from services import parsing

        resumes = self.repo.list_resumes(candidate_id)
        cand = self.repo.get_candidate(candidate_id)
        if not resumes or not cand:
            return {"ok": False, "message": "No stored resume text to scan."}
        parsed = parsing.parse_resume(resumes[0]["text"])
        merged = {**cand, "experience_entries": parsed["experience_entries"], "organizations": parsed["organizations"]}
        if cand["experience_years"] is None and parsed["experience_years"] is not None:
            merged["experience_years"] = parsed["experience_years"]
            merged["experience_source"] = parsed["experience_source"]
        merged["skills"] = sorted(set(cand["skills"]) | set(parsed["skills"]), key=str.lower)
        self.gateway.call("ats", "update_candidate", candidate_id=candidate_id, profile_json=json.dumps(merged, default=str))
        for app in self.repo.list_applications(candidate_id=candidate_id):
            self.matching.match_application(app["id"])
        return {"ok": True, "entries": len(parsed["experience_entries"]), "organizations": parsed["organizations"]}

    def apply_to_job(self, candidate_id: str, job_id: str) -> tuple[Optional[str], list[str]]:
        made = self.gateway.call("ats", "create_application", candidate_id=candidate_id, job_id=job_id)
        if not made["ok"]:
            return None, ["This candidate already has an application for that job."]
        self._hand_off(candidate_id, made["application_id"], job_id)
        return made["application_id"], []

    # ------------------------------------------------- ranking and status
    def rank_job(self, job_id: str, recompute: bool = False) -> list[dict]:
        return self.ranking.rank(job_id, recompute=recompute)

    def change_status(self, application_id: str, new_status: str, reason: str) -> list[str]:
        if new_status not in VALID_STATUSES:
            return ["Unknown status."]
        if len((reason or "").strip()) < 3:
            return ["A reason is required for every status change (at least 3 characters)."]
        app = self.repo.get_application(application_id)
        if app is None:
            return ["Application not found."]
        if app["status"] == new_status:
            return ["The application is already in that status."]
        self.gateway.call("ats", "update_application_status", application_id=application_id,
                          new_status=new_status, reason=reason.strip(), actor="recruiter")
        if new_status == "shortlisted":  # recruiter approval triggers the A2A message to the interview agent
            self.bus.send("orchestrator", "interview_coordination", "shortlist_approved", {"application_id": application_id})
        return []

    # --------------------------------------------------------- misc helpers
    def close(self) -> None:
        self.gateway.close()

    def update_weights(self, weights: dict) -> None:
        self.repo.set_setting("weights", weights)

    def resume_bytes(self, resume: dict) -> Optional[bytes]:
        path = self.upload_dir / resume["stored_name"]
        return path.read_bytes() if path.exists() else None

    def delete_demo_data(self) -> dict:
        out = self.repo.delete_demo_data()
        self.index.delete_candidates(out.pop("candidate_ids"))
        for name in out.pop("stored_files"):
            (self.upload_dir / name).unlink(missing_ok=True)
        return out
