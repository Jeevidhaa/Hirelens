"""Central configuration. Nothing here contains secrets; keys come from the environment."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

try:  # optional: load a local .env if python-dotenv is installed
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env", override=False)
except ImportError:
    pass

APP_NAME = "HireLens"
APP_TAGLINE = "Evidence-based recruitment support"
APP_VERSION = "1.0.0"

DATA_DIR = Path(os.getenv("RECRUIT_DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = Path(os.getenv("RECRUIT_DB_PATH", str(DATA_DIR / "recruitment.db")))
UPLOAD_DIR = Path(os.getenv("RECRUIT_UPLOAD_DIR", str(DATA_DIR / "uploads")))

MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "5"))
ALLOWED_EXTENSIONS = (".pdf", ".docx", ".txt")

# Pre-interview score weights. Interview feedback is deliberately NOT part of this score.
DEFAULT_WEIGHTS = {
    "required_skills": 0.45,
    "experience": 0.30,
    "preferred_skills": 0.15,
    "completeness": 0.10,
}
WEIGHT_LABELS = {
    "required_skills": "Required skill coverage",
    "experience": "Experience alignment",
    "preferred_skills": "Preferred skill coverage",
    "completeness": "Profile and evidence completeness",
}

# (key, label). Statuses are only ever changed by a recruiter action.
PIPELINE_STATUSES = [
    ("new", "New"),
    ("under_review", "Under review"),
    ("shortlisted", "Shortlisted"),
    ("interview", "Interview scheduled"),
    ("interviewed", "Interviewed"),
    ("selected", "Selected"),
    ("not_progressed", "Not progressed"),
]
STATUS_LABEL = dict(PIPELINE_STATUSES)
STATUS_BADGE_COLOR = {
    "new": "gray",
    "under_review": "orange",
    "shortlisted": "green",
    "interview": "blue",
    "interviewed": "blue",
    "selected": "green",
    "not_progressed": "gray",
}

# Optional AI explanations. The core flow works without these.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

USE_VECTOR = os.getenv("USE_VECTOR", "1") != "0"
EMBED_MODEL = os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2")
USE_MCP = os.getenv("USE_MCP", "1") != "0"
