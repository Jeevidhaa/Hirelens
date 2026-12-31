"""Validate uploads and extract text. PDF bytes are never decoded as text."""
from __future__ import annotations

import io
import os
from dataclasses import dataclass, field

import config

try:
    import pymupdf  # PyMuPDF >= 1.24
except ImportError:  # pragma: no cover
    try:
        import fitz as pymupdf
    except ImportError:
        pymupdf = None

try:
    import docx as python_docx
except ImportError:  # pragma: no cover
    python_docx = None

MIN_USEFUL_CHARS = 40


@dataclass
class Extraction:
    file_name: str
    file_type: str = ""
    status: str = "failed"  # complete | needs_ocr | failed
    text: str = ""
    pages: list[str] = field(default_factory=list)
    page_count: int | None = None
    warnings: list[str] = field(default_factory=list)
    error: str = ""


def validate_upload(file_name: str, data: bytes) -> str | None:
    """Return an error message, or None when the file is acceptable."""
    ext = os.path.splitext(file_name)[1].lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        return f"Unsupported file type '{ext or 'none'}'. Allowed: PDF, DOCX, TXT."
    if not data:
        return "The file is empty."
    limit = config.MAX_FILE_MB * 1024 * 1024
    if len(data) > limit:
        return f"File is {len(data) / 1024 / 1024:.1f} MB; the limit is {config.MAX_FILE_MB} MB."
    if ext == ".pdf" and not data.lstrip()[:5].startswith(b"%PDF"):
        return "This file has a .pdf name but is not a valid PDF."
    if ext == ".docx" and data[:2] != b"PK":
        return "This file has a .docx name but is not a valid DOCX document."
    return None


def _decode_text(data: bytes) -> tuple[str, list[str]]:
    warnings: list[str] = []
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace"), warnings
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc), warnings
        except UnicodeDecodeError:
            continue
    warnings.append("Text encoding was unclear; some characters may be wrong.")
    return data.decode("latin-1", errors="replace"), warnings


def _extract_pdf(data: bytes, res: Extraction) -> None:
    if pymupdf is None:
        res.error = "PDF support needs the PyMuPDF package. Run: pip install pymupdf"
        return
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # corrupt or encrypted
        res.error = f"The PDF could not be opened ({type(exc).__name__})."
        return
    try:
        if doc.needs_pass:
            res.error = "The PDF is password protected."
            return
        res.pages = [page.get_text("text") for page in doc]
        res.page_count = len(res.pages)
    finally:
        doc.close()
    res.text = "\n".join(res.pages).strip()


def _extract_docx(data: bytes, res: Extraction) -> None:
    if python_docx is None:
        res.error = "DOCX support needs python-docx. Run: pip install python-docx"
        return
    try:
        document = python_docx.Document(io.BytesIO(data))
    except Exception as exc:
        res.error = f"The DOCX file could not be read ({type(exc).__name__})."
        return
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    res.text = "\n".join(parts).strip()
    res.pages = [res.text]


def extract(file_name: str, data: bytes) -> Extraction:
    res = Extraction(file_name=file_name, file_type=os.path.splitext(file_name)[1].lower().lstrip("."))
    problem = validate_upload(file_name, data)
    if problem:
        res.error = problem
        return res
    if res.file_type == "pdf":
        _extract_pdf(data, res)
    elif res.file_type == "docx":
        _extract_docx(data, res)
    else:
        res.text, res.warnings = _decode_text(data)
        res.text = res.text.strip()
        res.pages = [res.text]
    if res.error:
        return res
    if len(res.text) < MIN_USEFUL_CHARS:
        if res.file_type == "pdf":
            res.status = "needs_ocr"
            res.error = ("No selectable text was found. This looks like a scanned or image-only PDF. "
                         "OCR is not implemented in this version; upload a text-based PDF, a DOCX or a TXT file.")
        else:
            res.error = "Very little text was found in this file."
        return res
    res.status = "complete"
    return res
