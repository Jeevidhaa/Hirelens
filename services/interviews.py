"""Interview scheduling rules: overlap detection, slot suggestions, feedback validation."""
from __future__ import annotations

from datetime import datetime, timedelta

WORK_START, WORK_END = 9, 18
SLOT_STEP_MIN = 30
MODES = ["Video", "Phone", "On-site"]
RECOMMENDATIONS = ["Strong yes", "Yes", "Undecided", "No", "Strong no"]


def end_of(start: datetime, minutes: int) -> datetime:
    return start + timedelta(minutes=minutes)


def overlaps(a_start: datetime, a_min: int, b_start: datetime, b_min: int) -> bool:
    """Half-open intervals: back-to-back interviews do not overlap."""
    return a_start < end_of(b_start, b_min) and b_start < end_of(a_start, a_min)


def find_conflicts(existing: list[dict], start: datetime, minutes: int, ignore_id: str | None = None) -> list[dict]:
    out = []
    for iv in existing:
        if iv["status"] != "scheduled" or iv["id"] == ignore_id:
            continue
        if overlaps(start, minutes, datetime.fromisoformat(iv["start_time"]), iv["duration_minutes"]):
            out.append(iv)
    return out


def suggest_slots(existing: list[dict], day: datetime, minutes: int, limit: int = 6) -> list[datetime]:
    slots = []
    cur = day.replace(hour=WORK_START, minute=0, second=0, microsecond=0)
    last = day.replace(hour=WORK_END, minute=0, second=0, microsecond=0)
    while end_of(cur, minutes) <= last and len(slots) < limit:
        if not find_conflicts(existing, cur, minutes):
            slots.append(cur)
        cur += timedelta(minutes=SLOT_STEP_MIN)
    return slots


def validate_feedback(form: dict) -> tuple[dict, list[str]]:
    errors, clean = [], {}
    for k in ("technical", "communication", "problem_solving", "culture_fit"):
        try:
            v = int(form.get(k))
            if not 1 <= v <= 5:
                raise ValueError
            clean[k] = v
        except (TypeError, ValueError):
            errors.append(f"{k.replace('_', ' ').capitalize()} rating must be 1 to 5.")
    if form.get("recommendation") not in RECOMMENDATIONS:
        errors.append("Choose a recommendation.")
    clean["recommendation"] = form.get("recommendation", "")
    clean["comments"] = (form.get("comments") or "").strip()
    if len(clean["comments"]) < 5:
        errors.append("Add a short written comment (at least 5 characters).")
    return clean, errors
