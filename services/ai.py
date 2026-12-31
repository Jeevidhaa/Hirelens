"""Optional Gemini explanation. The core app never depends on this module working."""
from __future__ import annotations

import config


def is_configured() -> bool:
    return bool(config.GEMINI_API_KEY)


def sdk_available() -> bool:
    try:
        import google.genai  # noqa: F401
        return True
    except Exception:
        return False


def explain_with_evidence(job_title: str, requirements: list[str], snippets: list[dict]) -> tuple[bool, str]:
    """Send only retrieved snippets to Gemini. Returns (ok, text_or_error)."""
    if not is_configured():
        return False, "Gemini is not configured. Set GEMINI_API_KEY in your .env file to enable this."
    if not sdk_available():
        return False, "The google-genai package is not installed. Run: pip install google-genai"
    if not snippets:
        return False, "There are no retrieved snippets to send, so no AI explanation was requested."
    context = "\n".join(f"[{i + 1}] ({s['section']}) {s['text']}" for i, s in enumerate(snippets))
    prompt = (
        "You assist a recruiter. Using ONLY the numbered resume excerpts below, say which of the listed job "
        "requirements the excerpts support, citing excerpt numbers. If the excerpts do not contain enough "
        "evidence for a requirement, write 'insufficient evidence' for it. Do not guess, do not infer personal "
        "traits, and do not recommend hiring or rejecting.\n\n"
        f"Job: {job_title}\nRequirements: {', '.join(requirements)}\n\nExcerpts:\n{context}"
    )
    try:
        from google import genai

        client = genai.Client(api_key=config.GEMINI_API_KEY)
        resp = client.models.generate_content(model=config.GEMINI_MODEL, contents=prompt)
        return True, (resp.text or "").strip() or "The model returned no text."
    except Exception as exc:
        return False, f"Gemini request failed ({type(exc).__name__}). Check the key, model name and network."
