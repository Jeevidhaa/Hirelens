"""Input validation for recruiter forms. Returns (clean_data, errors)."""
from __future__ import annotations

import re

from services import skills as skill_lib

EMAIL_OK = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def split_list(value) -> list[str]:
    if isinstance(value, (list, tuple)):
        items = [str(v) for v in value]
    else:
        items = re.split(r"[,\n;]", value or "")
    seen, out = set(), []
    for it in items:
        it = re.sub(r"\s+", " ", it).strip()
        if it and it.lower() not in seen:
            seen.add(it.lower())
            out.append(it)
    return out


def normalise_skills(value) -> list[str]:
    seen, out = set(), []
    for s in split_list(value):
        c = skill_lib.canonical(s)
        if c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)
    return out


def entries_to_text(entries: list[dict]) -> str:
    return "\n".join(" | ".join(x for x in (e.get("role", ""), e.get("organization", ""), e.get("dates", "")) if x) if e.get("role") or e.get("dates")
                     else e.get("organization", "") for e in entries)


def text_to_entries(value) -> list[dict]:
    """Parse lines like 'Role | Organisation | Dates'. Two parts are role and organisation; one part is an organisation."""
    if isinstance(value, list):
        return [e for e in value if isinstance(e, dict) and e.get("organization")]
    out = []
    for ln in (value or "").splitlines():
        parts = [p.strip() for p in ln.split("|") if p.strip()]
        if not parts:
            continue
        if len(parts) == 1:
            out.append({"role": "", "organization": parts[0], "dates": ""})
        else:
            out.append({"role": parts[0], "organization": parts[1], "dates": parts[2] if len(parts) > 2 else ""})
    return out


def validate_job(form: dict) -> tuple[dict, list[str]]:
    errors = []
    title = (form.get("title") or "").strip()
    if len(title) < 3:
        errors.append("Job title is required (at least 3 characters).")
    description = (form.get("description") or "").strip()
    if len(description) < 20:
        errors.append("Description is required (at least 20 characters).")
    required = normalise_skills(form.get("required_skills"))
    if not required:
        errors.append("Add at least one required skill.")
    preferred = [s for s in normalise_skills(form.get("preferred_skills")) if s.lower() not in {r.lower() for r in required}]
    try:
        min_exp = float(form.get("min_experience") or 0)
        if not 0 <= min_exp <= 40:
            errors.append("Minimum experience must be between 0 and 40 years.")
    except (TypeError, ValueError):
        min_exp = 0
        errors.append("Minimum experience must be a number.")
    if not (form.get("department") or "").strip():
        errors.append("Department is required.")
    if not (form.get("location") or "").strip():
        errors.append("Location is required.")
    clean = {
        "title": title,
        "department": (form.get("department") or "").strip(),
        "location": (form.get("location") or "").strip(),
        "description": description,
        "required_skills": required,
        "preferred_skills": preferred,
        "min_experience": min_exp,
    }
    return clean, errors


def validate_candidate(form: dict) -> tuple[dict, list[str]]:
    errors = []
    name = (form.get("name") or "").strip()
    if not name:
        errors.append("Candidate name is required. Enter it if the resume did not show one.")
    email = (form.get("email") or "").strip()
    if email and not EMAIL_OK.match(email):
        errors.append("Email address does not look valid.")
    exp = form.get("experience_years")
    if exp in ("", None):
        exp = None
    else:
        try:
            exp = float(exp)
            if not 0 <= exp <= 50:
                errors.append("Experience must be between 0 and 50 years, or left unknown.")
        except (TypeError, ValueError):
            errors.append("Experience must be a number or left unknown.")
            exp = None
    clean = {
        "name": name,
        "email": email,
        "phone": (form.get("phone") or "").strip(),
        "skills": normalise_skills(form.get("skills")),
        "education": split_list(form.get("education")),
        "experience_years": exp,
        "experience_source": form.get("experience_source", "unknown") if exp is not None else "unknown",
        "projects": split_list(form.get("projects")),
        "experience_entries": text_to_entries(form.get("experience_entries", "")),
        "notes": (form.get("notes") or "").strip(),
    }
    seen, orgs = set(), []
    for e in clean["experience_entries"]:
        if e["organization"].lower() not in seen:
            seen.add(e["organization"].lower())
            orgs.append(e["organization"])
    clean["organizations"] = orgs
    unknown = [f for f in ("email", "phone", "skills", "education") if not clean[f]]
    if exp is None:
        unknown.append("experience_years")
    clean["unknown_fields"] = unknown
    return clean, errors
