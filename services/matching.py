"""Job-specific, explainable scoring. Pure functions: no database or UI access.

Rules that matter:
- Candidates are compared only with the selected job.
- Profile completeness is reported separately from job fit.
- Unknown evidence is excluded and flagged, never scored as zero.
- Interview feedback is never part of this score.
- Nothing here rejects anyone. The output is decision support.
"""
from __future__ import annotations

from typing import Optional

import config
from services import skills as skill_lib

PARTIAL_CREDIT = 0.5


def normalise_weights(weights: Optional[dict]) -> dict:
    w = {k: float((weights or {}).get(k, v)) for k, v in config.DEFAULT_WEIGHTS.items()}
    total = sum(max(v, 0) for v in w.values())
    if total <= 0:
        return dict(config.DEFAULT_WEIGHTS)
    return {k: max(v, 0) / total for k, v in w.items()}


def classify_skills(job_skills: list[str], candidate_skills: list[str], resume_text: str) -> dict:
    """Split job skills into matched, partial and missing, with the reason for each."""
    cand_keys = {skill_lib.key(s) for s in candidate_skills}
    matched, partial, missing = [], [], []
    for js in job_skills:
        jk = skill_lib.key(js)
        if jk in cand_keys:
            matched.append({"skill": js, "how": "listed in profile"})
            continue
        # Skills outside the taxonomy cannot be extracted automatically, so look in the resume text.
        if skill_lib.canonical(js) not in skill_lib.SKILLS and skill_lib.mention_pattern(js).search(resume_text or ""):
            matched.append({"skill": js, "how": "mentioned in resume text"})
            continue
        related = [s for s in candidate_skills if skill_lib.same_family(js, s)]
        if related:
            partial.append({"skill": js, "how": f"related skill found: {', '.join(related[:3])}"})
        else:
            missing.append({"skill": js, "how": "no evidence found"})
    return {"matched": matched, "partial": partial, "missing": missing}


def coverage(cls: dict) -> Optional[float]:
    total = len(cls["matched"]) + len(cls["partial"]) + len(cls["missing"])
    if total == 0:
        return None
    return (len(cls["matched"]) + PARTIAL_CREDIT * len(cls["partial"])) / total


def completeness(candidate: dict, resume_text: str) -> tuple[float, list[str]]:
    checks = {
        "name": bool(candidate.get("name")),
        "email": bool(candidate.get("email")),
        "phone": bool(candidate.get("phone")),
        "skills": bool(candidate.get("skills")),
        "education": bool(candidate.get("education")),
        "experience": candidate.get("experience_years") is not None,
        "resume text": len((resume_text or "").strip()) >= 200,
    }
    missing = [k for k, ok in checks.items() if not ok]
    return sum(checks.values()) / len(checks), missing


def score_candidate(candidate: dict, job: dict, resume_text: str, weights: Optional[dict] = None) -> dict:
    w = normalise_weights(weights)
    req = classify_skills(job.get("required_skills", []), candidate.get("skills", []), resume_text)
    pref = classify_skills(job.get("preferred_skills", []), candidate.get("skills", []), resume_text)
    req_cov, pref_cov = coverage(req), coverage(pref)

    min_exp = float(job.get("min_experience") or 0)
    cand_exp = candidate.get("experience_years")
    exp_note = ""
    if min_exp <= 0:
        exp_score, exp_note = 1.0, "The job has no minimum experience."
    elif cand_exp is None:
        exp_score, exp_note = None, "Candidate experience is unknown, so this component is excluded and flagged for review."
    else:
        exp_score = min(1.0, float(cand_exp) / min_exp)
        exp_note = f"{cand_exp:g} years found against {min_exp:g} required."

    comp, comp_missing = completeness(candidate, resume_text)

    parts = {
        "required_skills": req_cov,
        "experience": exp_score,
        "preferred_skills": pref_cov,
    }
    fit_weights = {k: w[k] for k, v in parts.items() if v is not None}
    fit_total_w = sum(fit_weights.values())
    job_fit = sum(parts[k] * fit_weights[k] for k in fit_weights) / fit_total_w if fit_total_w else 0.0

    all_parts = {**parts, "completeness": comp}
    active = {k: w[k] for k, v in all_parts.items() if v is not None}
    total_w = sum(active.values())
    total = sum(all_parts[k] * active[k] for k in active) / total_w if total_w else 0.0
    effective = {k: (active[k] / total_w if k in active else 0.0) for k in all_parts}

    components = []
    for k in ("required_skills", "experience", "preferred_skills", "completeness"):
        score = all_parts[k]
        components.append({
            "key": k,
            "label": config.WEIGHT_LABELS[k],
            "configured_weight": round(w[k], 4),
            "effective_weight": round(effective[k], 4),
            "score": None if score is None else round(score, 4),
            "contribution": None if score is None else round(score * effective[k], 4),
        })

    review_reasons = []
    if cand_exp is None and min_exp > 0:
        review_reasons.append("Experience could not be determined from the resume.")
    if comp_missing:
        review_reasons.append("Profile is missing: " + ", ".join(comp_missing) + ".")
    if req["missing"] and req_cov is not None and req_cov < 0.5:
        review_reasons.append("Fewer than half of the required skills have evidence; check the resume wording before deciding.")
    if not candidate.get("skills"):
        review_reasons.append("No skills were extracted; the resume may use unusual wording.")

    result = {
        "total": round(total, 4),
        "job_fit": round(job_fit, 4),
        "completeness": round(comp, 4),
        "required": req,
        "preferred": pref,
        "required_coverage": None if req_cov is None else round(req_cov, 4),
        "preferred_coverage": None if pref_cov is None else round(pref_cov, 4),
        "experience": {"candidate_years": cand_exp, "required_years": min_exp,
                       "score": None if exp_score is None else round(exp_score, 4), "note": exp_note,
                       "source": candidate.get("experience_source", "unknown")},
        "components": components,
        "completeness_missing": comp_missing,
        "review_needed": bool(review_reasons),
        "review_reasons": review_reasons,
        "weights_used": {k: round(v, 4) for k, v in w.items()},
    }
    result["explanation"] = explain(result)
    return result


def explain(r: dict) -> str:
    req, pref = r["required"], r["preferred"]
    lines = []
    n_req = len(req["matched"]) + len(req["partial"]) + len(req["missing"])
    if n_req:
        lines.append(
            f"Required skills: {len(req['matched'])} of {n_req} matched, {len(req['partial'])} partially matched "
            f"(related skill only, counted at {int(PARTIAL_CREDIT * 100)}%), {len(req['missing'])} without evidence."
        )
    else:
        lines.append("The job lists no required skills, so this component is excluded.")
    n_pref = len(pref["matched"]) + len(pref["partial"]) + len(pref["missing"])
    if n_pref:
        lines.append(f"Preferred skills: {len(pref['matched'])} of {n_pref} matched.")
    lines.append("Experience: " + r["experience"]["note"])
    lines.append(f"Profile completeness is {r['completeness'] * 100:.0f}% and carries a small weight; it is shown separately from job fit ({r['job_fit'] * 100:.0f}%).")
    excluded = [c["label"] for c in r["components"] if c["score"] is None]
    if excluded:
        lines.append("Excluded for lack of data (weights redistributed): " + ", ".join(excluded) + ".")
    lines.append("This score is decision support only. The recruiter decides who is shortlisted.")
    return "\n".join(lines)
