"""Deterministic resume parsing. Unknown stays unknown; nothing is invented."""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from services import skills as skill_lib

SECTION_ALIASES = {
    "summary": ["summary", "professional summary", "profile", "objective", "career objective", "about me", "about"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "skills summary", "tech stack", "technologies"],
    "experience": ["experience", "work experience", "professional experience", "employment", "employment history",
                   "internships", "internship", "internship experience", "work history", "training", "industrial training",
                   "work experience and internships", "experience and internships", "internships and training",
                   "relevant experience", "work experience & internships", "internship & training", "summer internship",
                   "internship and work experience", "professional experience and internships"],
    "education": ["education", "academic background", "academics", "qualifications", "educational qualifications"],
    "projects": ["projects", "academic projects", "personal projects", "key projects", "project experience"],
    "certifications": ["certifications", "certificates", "courses"],
    "achievements": ["achievements", "awards", "honors", "honours", "accomplishments"],
}
_HEADING_TO_SECTION = {alias: sec for sec, aliases in SECTION_ALIASES.items() for alias in aliases}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<![\w@])\+?\d[\d\s().-]{8,16}\d(?!\w)")
DEGREE_RE = re.compile(
    r"\b(b\.?\s?tech|m\.?\s?tech|b\.?\s?e\.?|m\.?\s?e\.?|b\.?\s?sc|m\.?\s?sc|bca|mca|mba|b\.?\s?com|m\.?\s?com|"
    r"bachelor[s]?|master[s]?|ph\.?\s?d|diploma|associate degree|high school|senior secondary|secondary school)\b",
    re.IGNORECASE,
)
ORG_SUFFIX_RE = re.compile(
    r"\b(technologies|technology|pvt\.?|ltd\.?|limited|inc\.?|llc|corp\.?|corporation|solutions|systems|labs|"
    r"authority|bank|university|institute|consulting|software|services|group)\b", re.IGNORECASE)

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_DASH = "\u2013\u2014-"
RANGE_RE = re.compile(
    r"(?P<s>(?:[A-Za-z]{3,9}\.?,?\s+)?\d{4})\s*(?:[" + _DASH + r"]|\bto\b)\s*"
    r"(?P<e>(?:[A-Za-z]{3,9}\.?,?\s+)?\d{4}|present|current|till date|ongoing|now)",
    re.IGNORECASE,
)
EXPLICIT_EXP = [
    re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:[A-Za-z]+\s+){0,3}?experience", re.IGNORECASE),
    re.compile(r"experience\s*(?:of|:)?\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", re.IGNORECASE),
]


def heading_of(line: str) -> Optional[str]:
    clean = re.sub(r"[\s:#*_=|\-]+$", "", re.sub(r"^[\s#*_=|\-]+", "", line.strip()))
    if not clean or len(clean) > 40:
        return None
    return _HEADING_TO_SECTION.get(clean.lower())


def split_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.splitlines():
        sec = heading_of(line)
        if sec:
            current = sec
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


def _clean_lines(block: str) -> list[str]:
    out = []
    for ln in block.splitlines():
        ln = re.sub(r"^[\s\u2022\u25cf\u25aa\u2023*>\-]+", "", ln).strip()
        if ln:
            out.append(ln)
    return out


# ------------------------------------------------------------------ fields
def find_email(text: str) -> str:
    m = EMAIL_RE.search(text)
    return m.group(0) if m else ""


def find_phone(text: str) -> str:
    for m in PHONE_RE.finditer(text):
        raw = m.group(0).strip()
        digits = re.sub(r"\D", "", raw)
        if not 10 <= len(digits) <= 13:
            continue
        if RANGE_RE.search(raw) and len(digits) == 8:
            continue
        return raw
    return ""


def find_name(text: str, email: str = "") -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()][:8]
    for ln in lines:
        m = re.match(r"(?i)^name\s*[:\-]\s*(.+)$", ln)
        if m:
            return _tidy_name(m.group(1))
    bad = re.compile(r"(resume|curriculum|vitae|email|phone|mobile|linkedin|github|http|www\.|@|\d)", re.IGNORECASE)
    for ln in lines:
        if heading_of(ln) or bad.search(ln):
            continue
        words = ln.replace(",", " ").split()
        if 2 <= len(words) <= 4 and all(re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*", w) for w in words):
            return _tidy_name(ln)
    return ""


def _tidy_name(name: str) -> str:
    name = re.sub(r"\s+", " ", name).strip()
    return name.title() if name.isupper() else name


def _month_index(token: str, default_month: int) -> int:
    parts = re.findall(r"[A-Za-z]+|\d{4}", token)
    year = int(next(p for p in parts if p.isdigit()))
    month = default_month
    for p in parts:
        if p.isalpha() and p[:3].lower() in MONTHS:
            month = MONTHS[p[:3].lower()]
    return year * 12 + (month - 1)


def experience_from_dates(experience_text: str, today: Optional[date] = None) -> Optional[float]:
    """Union of dated ranges in the experience section, in years (None when no ranges exist)."""
    today = today or date.today()
    now_idx = today.year * 12 + today.month - 1
    spans = []
    for m in RANGE_RE.finditer(experience_text):
        try:
            start = _month_index(m.group("s"), 1)
            end_tok = m.group("e")
            end = now_idx if end_tok.lower() in {"present", "current", "till date", "ongoing", "now"} else _month_index(end_tok, 12)
        except StopIteration:
            continue
        end = min(end, now_idx)
        if end >= start:
            spans.append((start, end))
    if not spans:
        return None
    spans.sort()
    merged = [list(spans[0])]
    for s, e in spans[1:]:
        if s <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    months = sum(e - s + 1 for s, e in merged)
    return round(months / 12, 1)


def experience_from_statement(text: str) -> Optional[float]:
    for pat in EXPLICIT_EXP:
        m = pat.search(text)
        if m:
            value = float(m.group(1))
            if 0 <= value <= 50:
                return value
    return None


ROLE_RE = re.compile(
    r"\b(intern|interns|internship|trainee|engineer|developer|analyst|associate|consultant|manager|assistant|researcher|research|"
    r"apprentice|architect|designer|administrator|executive|lead|sde|programmer|tester|specialist|coordinator|volunteer|"
    r"fellow|scientist)\b", re.IGNORECASE)
CITIES = {"delhi", "new delhi", "noida", "gurugram", "gurgaon", "bengaluru", "bangalore", "mumbai", "pune", "hyderabad",
          "chennai", "kolkata", "remote", "india", "ghaziabad", "faridabad", "jaipur", "chandigarh", "ahmedabad", "hybrid", "on-site"}
BULLET_RE = re.compile(r"^[\u2022\u25cf\u25aa\u2023*>\-]\s*")
_SPLIT_RE = re.compile(r"\s*\|\s*|\s+[" + _DASH + r"]\s+|\s+at\s+|\s*[()]\s*|,\s+|\s*:\s+", re.IGNORECASE)


def _split_dates(line: str) -> tuple[str, str]:
    m = RANGE_RE.search(line)
    if not m:
        return line, ""
    return (line[:m.start()] + " " + line[m.end():]).strip(), m.group(0).strip()


def _pieces(text: str) -> list[str]:
    out = []
    for p in _SPLIT_RE.split(text):
        p = (p or "").strip(" ,.;-()[]")
        if p:
            out.append(p)
    return out


def _is_org_like(piece: str) -> bool:
    words = piece.split()
    if not 1 <= len(words) <= 7 or piece.lower() in CITIES or re.fullmatch(r"[\d\W]+", piece):
        return False
    if ROLE_RE.search(piece) and not ORG_SUFFIX_RE.search(piece):
        return False
    return bool(ORG_SUFFIX_RE.search(piece)) or all(w[:1].isupper() or w.lower() in {"of", "and", "&", "the", "for"} for w in words)


def _pick_org(pieces: list[str]) -> str:
    cands = [p for p in pieces if _is_org_like(p)]
    for p in cands:
        if ORG_SUFFIX_RE.search(p):
            return p
    return cands[0] if cands else ""


def find_experience_entries(block: str) -> list[dict]:
    """Roles and internships as {role, organization, dates}. Only entries with an organisation are kept."""
    lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
    entries, used = [], set()
    for i, raw in enumerate(lines):
        if i in used or BULLET_RE.match(raw) or len(raw) > 150:
            continue
        text, dates = _split_dates(raw)
        pieces = _pieces(text)
        if not pieces:
            continue
        roles = [p for p in pieces if ROLE_RE.search(p)]
        others = [p for p in pieces if p not in roles]
        org, role = "", ""
        if roles:
            role = roles[0]
            org = _pick_org(others)
            if not org and i + 1 < len(lines) and not BULLET_RE.match(lines[i + 1]):
                nxt_text, nxt_dates = _split_dates(lines[i + 1])
                cand = _pick_org(_pieces(nxt_text)) if not ROLE_RE.search(nxt_text) else ""
                if cand:
                    org, used = cand, used | {i + 1}
                    dates = dates or nxt_dates
        elif _pick_org(pieces) and ORG_SUFFIX_RE.search(_pick_org(pieces)):
            org = _pick_org(pieces)
            if i + 1 < len(lines) and not BULLET_RE.match(lines[i + 1]):
                nxt_text, nxt_dates = _split_dates(lines[i + 1])
                nxt_roles = [p for p in _pieces(nxt_text) if ROLE_RE.search(p)]
                if nxt_roles:
                    role, used = nxt_roles[0], used | {i + 1}
                    dates = dates or nxt_dates
        if not org:
            continue
        if not dates:  # dates are often on the following line
            for j in (i + 1, i + 2):
                if j < len(lines) and not BULLET_RE.match(lines[j]):
                    t2, d2 = _split_dates(lines[j])
                    if d2 and not _pieces(t2):
                        dates = d2
                        used.add(j)
                        break
        entries.append({"role": role, "organization": org, "dates": dates})
    seen, out = set(), []
    for e in entries:
        k = (e["organization"].lower(), e["role"].lower())
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out[:12]


def experience_pool(sections: dict[str, str], text: str) -> str:
    """The text where work history lives: the experience section, else everything except obvious non-work sections."""
    if sections.get("experience"):
        return sections["experience"]
    skip = {"education", "projects", "skills", "certifications", "summary", "achievements"}
    rest = "\n".join(v for k, v in sections.items() if k not in skip)
    return rest if re.search(r"intern|trainee|worked|employ", rest, re.IGNORECASE) else ""


def organizations_of(entries: list[dict]) -> list[str]:
    seen, out = set(), []
    for e in entries:
        if e["organization"].lower() not in seen:
            seen.add(e["organization"].lower())
            out.append(e["organization"])
    return out


def find_education(sections: dict[str, str], text: str) -> list[str]:
    lines = _clean_lines(sections.get("education", ""))
    pool = lines if lines else [ln.strip() for ln in text.splitlines()]
    out = [ln for ln in pool if DEGREE_RE.search(ln) and len(ln) <= 160]
    if lines and not out:
        out = lines[:3]
    return out[:6]


def find_projects(sections: dict[str, str]) -> list[str]:
    out = []
    for ln in sections.get("projects", "").splitlines():
        raw = ln.strip()
        if not raw or re.match(r"^[\u2022\u25cf\u25aa*>\-]", raw):
            continue
        if len(raw) <= 90:
            out.append(raw)
    return out[:8]


def find_skill_list(sections: dict[str, str], text: str) -> list[str]:
    found = set(skill_lib.find_skills(text))
    skills_block = sections.get("skills", "")
    if skills_block:
        found |= set(skill_lib.find_skills(skills_block, skills_context=True))
        for ln in skills_block.splitlines():
            body = ln.split(":", 1)[1] if ":" in ln else ln
            for tok in re.split(r"[,;|\u2022/]", body):
                tok = re.sub(r"\s+", " ", tok).strip(" .-\t")
                if 1 < len(tok) <= 28 and len(tok.split()) <= 3 and not re.search(r"\d{4}", tok):
                    c = skill_lib.canonical(tok)
                    if c in skill_lib.SKILLS:
                        found.add(c)
    return sorted(found, key=str.lower)


# ----------------------------------------------------------------- profile
def parse_resume(text: str, today: Optional[date] = None) -> dict:
    sections = split_sections(text)
    email = find_email(text)
    phone = find_phone(text)
    name = find_name(text, email)
    exp_text = experience_pool(sections, text)
    entries = find_experience_entries(exp_text) if exp_text else []
    stated = experience_from_statement(text)
    dated = experience_from_dates(exp_text, today) if exp_text else None
    if stated is not None:
        years, source = stated, "stated in resume"
    elif dated is not None:
        years, source = dated, "calculated from dated roles"
    else:
        years, source = None, "unknown"

    profile = {
        "name": name,
        "email": email,
        "phone": phone,
        "skills": find_skill_list(sections, text),
        "education": find_education(sections, text),
        "experience_years": years,
        "experience_source": source,
        "projects": find_projects(sections),
        "experience_entries": entries,
        "organizations": organizations_of(entries),
    }
    unknown = []
    for f in ("name", "email", "phone", "skills", "education"):
        if not profile[f]:
            unknown.append(f)
    if years is None:
        unknown.append("experience_years")
    profile["unknown_fields"] = unknown
    return profile
