"""Persistence layer. Only SQL lives here; business rules live in services and agents."""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from typing import Any, Optional

from database.db import connect, init_db


class DuplicateApplication(Exception):
    """The candidate already has an application for this job."""


class DuplicateEmail(Exception):
    """Another candidate already uses this email."""


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _loads(value, default):
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


JSON_FIELDS = {
    "jobs": ("required_skills", "preferred_skills"),
    "candidates": ("skills", "education", "projects", "organizations", "experience_entries", "unknown_fields"),
    "resumes": ("warnings",),
}


def _decode(row: Optional[sqlite3.Row], table: str) -> Optional[dict]:
    if row is None:
        return None
    d = dict(row)
    for f in JSON_FIELDS.get(table, ()):
        if f in d:
            d[f] = _loads(d[f], [])
    return d


class Repository:
    def __init__(self, db_path):
        self.db_path = db_path
        init_db(db_path)

    # ---------------------------------------------------------------- jobs
    def create_job(self, data: dict, is_demo: bool = False) -> str:
        jid, now = _id("job"), _now()
        with connect(self.db_path) as c:
            c.execute(
                """INSERT INTO jobs (id,title,department,location,status,description,
                   required_skills,preferred_skills,min_experience,is_demo,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    jid, data["title"], data.get("department", ""), data.get("location", ""),
                    "active", data.get("description", ""),
                    json.dumps(data.get("required_skills", [])),
                    json.dumps(data.get("preferred_skills", [])),
                    float(data.get("min_experience", 0) or 0), int(is_demo), now, now,
                ),
            )
            c.execute("INSERT INTO activity VALUES (?,?,?)", (_id("act"), f"Job created: {data['title']}", now))
        return jid

    def update_job(self, job_id: str, data: dict) -> None:
        with connect(self.db_path) as c:
            c.execute(
                """UPDATE jobs SET title=?, department=?, location=?, description=?,
                   required_skills=?, preferred_skills=?, min_experience=?, updated_at=? WHERE id=?""",
                (
                    data["title"], data.get("department", ""), data.get("location", ""),
                    data.get("description", ""), json.dumps(data.get("required_skills", [])),
                    json.dumps(data.get("preferred_skills", [])),
                    float(data.get("min_experience", 0) or 0), _now(), job_id,
                ),
            )
            c.execute("INSERT INTO activity VALUES (?,?,?)", (_id("act"), f"Job updated: {data['title']}", _now()))

    def set_job_status(self, job_id: str, status: str) -> None:
        with connect(self.db_path) as c:
            row = c.execute("SELECT title FROM jobs WHERE id=?", (job_id,)).fetchone()
            c.execute("UPDATE jobs SET status=?, updated_at=? WHERE id=?", (status, _now(), job_id))
            if row:
                verb = "archived" if status == "archived" else "reopened"
                c.execute("INSERT INTO activity VALUES (?,?,?)", (_id("act"), f"Job {verb}: {row['title']}", _now()))

    def get_job(self, job_id: str) -> Optional[dict]:
        with connect(self.db_path) as c:
            return _decode(c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone(), "jobs")

    def list_jobs(self, search: str = "", status: Optional[str] = None) -> list[dict]:
        sql = """SELECT j.*, (SELECT COUNT(*) FROM applications a WHERE a.job_id=j.id) AS application_count
                 FROM jobs j WHERE 1=1"""
        params: list[Any] = []
        if status:
            sql += " AND j.status=?"
            params.append(status)
        if search:
            sql += " AND (lower(j.title) LIKE ? OR lower(j.department) LIKE ? OR lower(j.location) LIKE ?)"
            params += [f"%{search.lower()}%"] * 3
        sql += " ORDER BY j.created_at DESC"
        with connect(self.db_path) as c:
            return [_decode(r, "jobs") for r in c.execute(sql, params).fetchall()]

    # ---------------------------------------------------------- candidates
    def find_candidate_by_email(self, email: str) -> Optional[dict]:
        if not email:
            return None
        with connect(self.db_path) as c:
            return _decode(c.execute("SELECT * FROM candidates WHERE lower(email)=lower(?)", (email,)).fetchone(), "candidates")

    def create_candidate(self, data: dict, is_demo: bool = False) -> str:
        cid, now = _id("cand"), _now()
        email = (data.get("email") or "").strip() or None
        try:
            with connect(self.db_path) as c:
                c.execute(
                    """INSERT INTO candidates (id,name,email,phone,skills,education,experience_years,
                       experience_source,projects,organizations,experience_entries,unknown_fields,notes,is_demo,created_at,updated_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        cid, data.get("name", ""), email, (data.get("phone") or "").strip() or None,
                        json.dumps(data.get("skills", [])), json.dumps(data.get("education", [])),
                        data.get("experience_years"), data.get("experience_source", "unknown"),
                        json.dumps(data.get("projects", [])), json.dumps(data.get("organizations", [])),
                        json.dumps(data.get("experience_entries", [])),
                        json.dumps(data.get("unknown_fields", [])), data.get("notes", ""),
                        int(is_demo), now, now,
                    ),
                )
                c.execute("INSERT INTO activity VALUES (?,?,?)", (_id("act"), f"Candidate added: {data.get('name') or 'Unnamed'}", now))
        except sqlite3.IntegrityError as exc:
            if "candidates" in str(exc) or "UNIQUE" in str(exc):
                raise DuplicateEmail(email) from exc
            raise
        return cid

    def update_candidate(self, cid: str, data: dict) -> None:
        email = (data.get("email") or "").strip() or None
        try:
            with connect(self.db_path) as c:
                c.execute(
                    """UPDATE candidates SET name=?, email=?, phone=?, skills=?, education=?,
                       experience_years=?, experience_source=?, projects=?, organizations=?,
                       experience_entries=?, unknown_fields=?, notes=?, updated_at=? WHERE id=?""",
                    (
                        data.get("name", ""), email, (data.get("phone") or "").strip() or None,
                        json.dumps(data.get("skills", [])), json.dumps(data.get("education", [])),
                        data.get("experience_years"), data.get("experience_source", "unknown"),
                        json.dumps(data.get("projects", [])), json.dumps(data.get("organizations", [])),
                        json.dumps(data.get("experience_entries", [])),
                        json.dumps(data.get("unknown_fields", [])), data.get("notes", ""), _now(), cid,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateEmail(email) from exc

    def get_candidate(self, cid: str) -> Optional[dict]:
        with connect(self.db_path) as c:
            return _decode(c.execute("SELECT * FROM candidates WHERE id=?", (cid,)).fetchone(), "candidates")

    def list_candidates(self) -> list[dict]:
        with connect(self.db_path) as c:
            rows = c.execute("SELECT * FROM candidates ORDER BY created_at DESC").fetchall()
        return [_decode(r, "candidates") for r in rows]

    # ------------------------------------------------------------- resumes
    def add_resume(self, candidate_id: str, meta: dict) -> str:
        rid = _id("res")
        with connect(self.db_path) as c:
            c.execute(
                """INSERT INTO resumes (id,candidate_id,file_name,stored_name,file_type,size_bytes,text,page_count,warnings,created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    rid, candidate_id, meta["file_name"], meta["stored_name"], meta["file_type"],
                    meta["size_bytes"], meta.get("text", ""), meta.get("page_count"),
                    json.dumps(meta.get("warnings", [])), _now(),
                ),
            )
        return rid

    def list_resumes(self, candidate_id: str) -> list[dict]:
        with connect(self.db_path) as c:
            rows = c.execute("SELECT * FROM resumes WHERE candidate_id=? ORDER BY created_at DESC, rowid DESC", (candidate_id,)).fetchall()
        return [_decode(r, "resumes") for r in rows]

    # -------------------------------------------------------------- chunks
    def replace_resume_chunks(self, resume_id: str, candidate_id: str, chunks: list[dict]) -> None:
        with connect(self.db_path) as c:
            c.execute("DELETE FROM chunks WHERE doc_type='resume' AND resume_id=?", (resume_id,))
            c.executemany(
                """INSERT INTO chunks (id,doc_type,resume_id,candidate_id,job_id,section,page,chunk_index,text)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                [
                    (_id("chk"), "resume", resume_id, candidate_id, None, ch["section"], ch.get("page"), ch["chunk_index"], ch["text"])
                    for ch in chunks
                ],
            )

    def replace_job_chunks(self, job_id: str, chunks: list[dict]) -> None:
        with connect(self.db_path) as c:
            c.execute("DELETE FROM chunks WHERE doc_type='job' AND job_id=?", (job_id,))
            c.executemany(
                """INSERT INTO chunks (id,doc_type,resume_id,candidate_id,job_id,section,page,chunk_index,text)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                [(_id("chk"), "job", None, None, job_id, ch["section"], None, ch["chunk_index"], ch["text"]) for ch in chunks],
            )

    def get_chunks(self, *, doc_type: str, candidate_id: Optional[str] = None,
                   resume_id: Optional[str] = None, job_id: Optional[str] = None) -> list[dict]:
        """Metadata filters are applied in SQL, before any scoring happens."""
        sql, params = "SELECT * FROM chunks WHERE doc_type=?", [doc_type]
        if candidate_id:
            sql += " AND candidate_id=?"
            params.append(candidate_id)
        if resume_id:
            sql += " AND resume_id=?"
            params.append(resume_id)
        if job_id:
            sql += " AND job_id=?"
            params.append(job_id)
        sql += " ORDER BY chunk_index"
        with connect(self.db_path) as c:
            return [dict(r) for r in c.execute(sql, params).fetchall()]

    # -------------------------------------------------------- applications
    def create_application(self, candidate_id: str, job_id: str) -> str:
        aid, now = _id("app"), _now()
        try:
            with connect(self.db_path) as c:
                c.execute(
                    "INSERT INTO applications (id,candidate_id,job_id,status,created_at,updated_at) VALUES (?,?,?,?,?,?)",
                    (aid, candidate_id, job_id, "new", now, now),
                )
                c.execute(
                    "INSERT INTO status_history (id,application_id,from_status,to_status,reason,actor,created_at) VALUES (?,?,?,?,?,?,?)",
                    (_id("sh"), aid, None, "new", "Application created", "system", now),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateApplication(f"{candidate_id}:{job_id}") from exc
        return aid

    def get_application(self, application_id: str) -> Optional[dict]:
        with connect(self.db_path) as c:
            row = c.execute(
                """SELECT a.*, c.name AS candidate_name, c.email AS candidate_email, j.title AS job_title
                   FROM applications a JOIN candidates c ON c.id=a.candidate_id JOIN jobs j ON j.id=a.job_id
                   WHERE a.id=?""",
                (application_id,),
            ).fetchone()
        return dict(row) if row else None

    def find_application(self, candidate_id: str, job_id: str) -> Optional[dict]:
        with connect(self.db_path) as c:
            row = c.execute("SELECT * FROM applications WHERE candidate_id=? AND job_id=?", (candidate_id, job_id)).fetchone()
        return dict(row) if row else None

    def list_applications(self, job_id: Optional[str] = None, candidate_id: Optional[str] = None,
                          status: Optional[str] = None) -> list[dict]:
        sql = """SELECT a.*, c.name AS candidate_name, c.email AS candidate_email, c.is_demo AS candidate_demo,
                        j.title AS job_title, j.is_demo AS job_demo,
                        m.total AS total, m.job_fit AS job_fit, m.completeness AS completeness, m.details AS match_details
                 FROM applications a
                 JOIN candidates c ON c.id=a.candidate_id
                 JOIN jobs j ON j.id=a.job_id
                 LEFT JOIN match_results m ON m.application_id=a.id WHERE 1=1"""
        params: list[Any] = []
        for col, val in (("a.job_id", job_id), ("a.candidate_id", candidate_id), ("a.status", status)):
            if val:
                sql += f" AND {col}=?"
                params.append(val)
        sql += " ORDER BY a.created_at DESC, a.rowid DESC"
        with connect(self.db_path) as c:
            rows = c.execute(sql, params).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["match_details"] = _loads(d.get("match_details"), None)
            out.append(d)
        return out

    def set_status(self, application_id: str, to_status: str, reason: str, actor: str = "recruiter") -> None:
        now = _now()
        with connect(self.db_path) as c:
            row = c.execute(
                """SELECT a.status, c.name FROM applications a JOIN candidates c ON c.id=a.candidate_id WHERE a.id=?""",
                (application_id,),
            ).fetchone()
            if row is None:
                raise KeyError(application_id)
            c.execute("UPDATE applications SET status=?, updated_at=? WHERE id=?", (to_status, now, application_id))
            c.execute(
                "INSERT INTO status_history (id,application_id,from_status,to_status,reason,actor,created_at) VALUES (?,?,?,?,?,?,?)",
                (_id("sh"), application_id, row["status"], to_status, reason, actor, now),
            )
            c.execute("INSERT INTO activity VALUES (?,?,?)", (_id("act"), f"{row['name'] or 'Candidate'} moved to {to_status.replace('_', ' ')}", now))

    def status_history(self, application_id: str) -> list[dict]:
        with connect(self.db_path) as c:
            rows = c.execute("SELECT * FROM status_history WHERE application_id=? ORDER BY created_at DESC, rowid DESC", (application_id,)).fetchall()
        return [dict(r) for r in rows]

    # -------------------------------------------------------- match results
    def save_match(self, application_id: str, result: dict) -> None:
        with connect(self.db_path) as c:
            c.execute("DELETE FROM match_results WHERE application_id=?", (application_id,))
            c.execute(
                "INSERT INTO match_results (id,application_id,total,job_fit,completeness,details,created_at) VALUES (?,?,?,?,?,?,?)",
                (_id("mat"), application_id, result["total"], result["job_fit"], result["completeness"], json.dumps(result), _now()),
            )

    def get_match(self, application_id: str) -> Optional[dict]:
        with connect(self.db_path) as c:
            row = c.execute("SELECT details FROM match_results WHERE application_id=?", (application_id,)).fetchone()
        return _loads(row["details"], None) if row else None

    # ----------------------------------------------------------- interviews
    _INTERVIEW_SQL = """SELECT i.*, a.job_id, a.candidate_id, c.name AS candidate_name, j.title AS job_title,
                               (SELECT COUNT(*) FROM feedback f WHERE f.interview_id=i.id) AS feedback_count
                        FROM interviews i JOIN applications a ON a.id=i.application_id
                        JOIN candidates c ON c.id=a.candidate_id JOIN jobs j ON j.id=a.job_id"""

    def create_interview(self, application_id: str, interviewer: str, start_iso: str, duration: int,
                         mode: str, notes: str) -> str:
        iid, now = _id("int"), _now()
        with connect(self.db_path) as c:
            c.execute(
                """INSERT INTO interviews (id,application_id,interviewer,start_time,duration_minutes,mode,status,notes,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (iid, application_id, interviewer, start_iso, duration, mode, "scheduled", notes, now, now),
            )
        return iid

    def update_interview(self, interview_id: str, **fields) -> None:
        allowed = {"interviewer", "start_time", "duration_minutes", "mode", "status", "notes"}
        sets = {k: v for k, v in fields.items() if k in allowed}
        if not sets:
            return
        sql = "UPDATE interviews SET " + ", ".join(f"{k}=?" for k in sets) + ", updated_at=? WHERE id=?"
        with connect(self.db_path) as c:
            c.execute(sql, [*sets.values(), _now(), interview_id])

    def get_interview(self, interview_id: str) -> Optional[dict]:
        with connect(self.db_path) as c:
            row = c.execute(self._INTERVIEW_SQL + " WHERE i.id=?", (interview_id,)).fetchone()
        return dict(row) if row else None

    def list_interviews(self, candidate_id: Optional[str] = None, interviewer: Optional[str] = None,
                        status: Optional[str] = None) -> list[dict]:
        sql, params = self._INTERVIEW_SQL + " WHERE 1=1", []
        if candidate_id:
            sql += " AND a.candidate_id=?"
            params.append(candidate_id)
        if interviewer:
            sql += " AND lower(i.interviewer)=lower(?)"
            params.append(interviewer)
        if status:
            sql += " AND i.status=?"
            params.append(status)
        sql += " ORDER BY i.start_time"
        with connect(self.db_path) as c:
            return [dict(r) for r in c.execute(sql, params).fetchall()]

    def add_feedback(self, interview_id: str, data: dict) -> str:
        fid = _id("fb")
        with connect(self.db_path) as c:
            c.execute(
                """INSERT INTO feedback (id,interview_id,technical,communication,problem_solving,culture_fit,recommendation,comments,created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (fid, interview_id, data["technical"], data["communication"], data["problem_solving"],
                 data["culture_fit"], data["recommendation"], data.get("comments", ""), _now()),
            )
        return fid

    def list_feedback(self, interview_id: Optional[str] = None, candidate_id: Optional[str] = None) -> list[dict]:
        sql = """SELECT f.*, i.interviewer, i.start_time, i.application_id, j.title AS job_title
                 FROM feedback f JOIN interviews i ON i.id=f.interview_id
                 JOIN applications a ON a.id=i.application_id JOIN jobs j ON j.id=a.job_id WHERE 1=1"""
        params: list[Any] = []
        if interview_id:
            sql += " AND f.interview_id=?"
            params.append(interview_id)
        if candidate_id:
            sql += " AND a.candidate_id=?"
            params.append(candidate_id)
        sql += " ORDER BY f.created_at DESC"
        with connect(self.db_path) as c:
            return [dict(r) for r in c.execute(sql, params).fetchall()]

    def interviewer_names(self) -> list[str]:
        with connect(self.db_path) as c:
            return [r[0] for r in c.execute("SELECT DISTINCT interviewer FROM interviews ORDER BY lower(interviewer)").fetchall()]

    # ------------------------------------------------- activity / settings
    def log_agent_message(self, task_id: str, sender: str, receiver: str, kind: str, payload: dict,
                          result_summary: str, status: str) -> None:
        with connect(self.db_path) as c:
            c.execute("INSERT INTO agent_messages VALUES (?,?,?,?,?,?,?,?,?)",
                      (_id("msg"), task_id, sender, receiver, kind, json.dumps(payload, default=str), result_summary, status, _now()))

    def recent_agent_messages(self, limit: int = 200) -> list[dict]:
        with connect(self.db_path) as c:
            rows = c.execute("SELECT * FROM agent_messages ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def log_activity(self, message: str) -> None:
        with connect(self.db_path) as c:
            c.execute("INSERT INTO activity VALUES (?,?,?)", (_id("act"), message, _now()))

    def recent_activity(self, limit: int = 8) -> list[dict]:
        with connect(self.db_path) as c:
            rows = c.execute("SELECT message, created_at FROM activity ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_setting(self, key: str, default=None):
        with connect(self.db_path) as c:
            row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return _loads(row["value"], default) if row else default

    def set_setting(self, key: str, value) -> None:
        with connect(self.db_path) as c:
            c.execute("INSERT INTO settings (key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))

    # -------------------------------------------------------------- metrics
    def counts(self) -> dict:
        now = _now()
        with connect(self.db_path) as c:
            q = lambda sql, p=(): c.execute(sql, p).fetchone()[0]  # noqa: E731
            return {
                "active_jobs": q("SELECT COUNT(*) FROM jobs WHERE status='active'"),
                "candidates": q("SELECT COUNT(*) FROM candidates"),
                "under_review": q("SELECT COUNT(*) FROM applications WHERE status IN ('new','under_review')"),
                "shortlisted": q("SELECT COUNT(*) FROM applications WHERE status='shortlisted'"),
                "upcoming_interviews": q("SELECT COUNT(*) FROM interviews WHERE status='scheduled' AND start_time>=?", (now,)),
                "applications": q("SELECT COUNT(*) FROM applications"),
                "demo_records": q("SELECT (SELECT COUNT(*) FROM candidates WHERE is_demo=1)+(SELECT COUNT(*) FROM jobs WHERE is_demo=1)"),
            }

    def pipeline_counts(self) -> dict:
        with connect(self.db_path) as c:
            rows = c.execute("SELECT status, COUNT(*) n FROM applications GROUP BY status").fetchall()
        return {r["status"]: r["n"] for r in rows}

    def delete_demo_data(self) -> dict:
        with connect(self.db_path) as c:
            nc = c.execute("SELECT COUNT(*) FROM candidates WHERE is_demo=1").fetchone()[0]
            nj = c.execute("SELECT COUNT(*) FROM jobs WHERE is_demo=1").fetchone()[0]
            stored = [r[0] for r in c.execute(
                "SELECT stored_name FROM resumes WHERE candidate_id IN (SELECT id FROM candidates WHERE is_demo=1)").fetchall()]
            ids = [r[0] for r in c.execute("SELECT id FROM candidates WHERE is_demo=1").fetchall()]
            c.execute("DELETE FROM candidates WHERE is_demo=1")
            c.execute("DELETE FROM jobs WHERE is_demo=1")
        return {"candidates": nc, "jobs": nj, "stored_files": stored, "candidate_ids": ids}
