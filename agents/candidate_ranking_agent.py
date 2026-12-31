"""Candidate Ranking Agent: rank the applicants of ONE selected job, with reasons."""
from __future__ import annotations

from agents.base import BaseAgent
from core.a2a import AgentCard


class CandidateRankingAgent(BaseAgent):
    card = AgentCard(
        name="candidate_ranking", title="Candidate Ranking Agent",
        description="Orders the applicants of a single job by explained score. Nobody is removed from the list.",
        accepts=["suitable_candidate", "low_match_for_review"], tools=["ats.list_applications", "ats.get_match_result"])

    def __init__(self, repo, gateway, bus, matcher):
        self.matcher = matcher
        super().__init__(repo, gateway, bus)

    def rank(self, job_id: str, recompute: bool = False) -> list[dict]:
        rows = []
        for app in self.ats("list_applications", job_id=job_id)["applications"]:
            result = None if recompute else app.get("match_details")
            if result is None:
                result = self.matcher.match_application(app["id"])
            comp = {c["key"]: c for c in result["components"]}
            rows.append({
                "application_id": app["id"], "candidate_id": app["candidate_id"],
                "candidate_name": app["candidate_name"] or "Unnamed", "status": app["status"],
                "total": result["total"], "job_fit": result["job_fit"],
                "required_coverage": result["required_coverage"],
                "experience_score": comp["experience"]["score"],
                "preferred_coverage": result["preferred_coverage"],
                "review_needed": result["review_needed"], "review_reasons": result["review_reasons"],
                "rationale": self._rationale(result),
            })
        rows.sort(key=lambda r: (-r["total"], -(r["required_coverage"] or 0), r["candidate_name"].lower()))
        for i, r in enumerate(rows, start=1):
            r["rank"] = i
        return rows

    def handle(self, kind: str, payload: dict, task_id: str) -> dict:
        rows = self.rank(payload["job_id"])
        mine = next((r for r in rows if r["application_id"] == payload["application_id"]), None)
        if not mine:
            return {"summary": "Candidate not found in the job's applicants."}
        flag = "" if kind == "suitable_candidate" else " Flagged for review."
        return {"summary": f"Ranked #{mine['rank']} of {len(rows)} for this job.{flag}", "rank": mine["rank"]}

    @staticmethod
    def _rationale(result: dict) -> str:
        req = result["required"]
        n = len(req["matched"]) + len(req["partial"]) + len(req["missing"])
        bits = [f"{len(req['matched'])}/{n} required skills matched" if n else "no required skills listed"]
        if req["missing"]:
            bits.append("missing: " + ", ".join(m["skill"] for m in req["missing"][:3]))
        exp = result["experience"]
        if exp["score"] is None:
            bits.append("experience unknown")
        elif exp["required_years"]:
            bits.append(f"experience {exp['candidate_years']:g} of {exp['required_years']:g} years")
        return "; ".join(bits)
