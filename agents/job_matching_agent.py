"""Job Matching Agent: compare one candidate with one selected job and forward the result to ranking."""
from __future__ import annotations

import json

import config
from agents.base import BaseAgent
from core.a2a import AgentCard
from services import matching

SUITABLE_FIT = 0.5  # guide for routing only; below it the candidate is still ranked and shown, never rejected


class JobMatchingAgent(BaseAgent):
    card = AgentCard(
        name="job_matching", title="Job Matching Agent",
        description="Scores a profile against the selected job's requirements and explains every component.",
        accepts=["shortlisted_profile"],
        tools=["ats.get_application", "ats.get_candidate", "ats.get_job", "ats.get_resume_text", "ats.save_match_result"])

    def weights(self) -> dict:
        return matching.normalise_weights(self.repo.get_setting("weights", config.DEFAULT_WEIGHTS))

    def match_application(self, application_id: str) -> dict:
        app = self.ats("get_application", application_id=application_id)["application"]
        candidate = self.ats("get_candidate", candidate_id=app["candidate_id"])["candidate"]
        job = self.ats("get_job", job_id=app["job_id"])["job"]
        text = self.ats("get_resume_text", candidate_id=app["candidate_id"])["text"]
        result = matching.score_candidate(candidate, job, text, self.weights())
        self.ats("save_match_result", application_id=application_id, result_json=json.dumps(result))
        return result

    def handle(self, kind: str, payload: dict, task_id: str) -> dict:
        result = self.match_application(payload["application_id"])
        suitable = result["job_fit"] >= SUITABLE_FIT
        msg_kind = "suitable_candidate" if suitable else "low_match_for_review"
        reply = self.bus.send(self.name, "candidate_ranking", msg_kind,
                              {"application_id": payload["application_id"], "job_id": payload["job_id"],
                               "job_fit": result["job_fit"], "total": result["total"]}, task_id)
        verdict = "suitable, forwarded to ranking" if suitable else "below the suitability guide, forwarded for recruiter review (not rejected)"
        return {"summary": f"Scored {result['total'] * 100:.0f}% overall, {result['job_fit'] * 100:.0f}% job fit: {verdict}. {reply.get('summary', '')}".strip(),
                "result": result}
