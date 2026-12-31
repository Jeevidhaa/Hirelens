"""ATS MCP server: jobs, candidates, applications, status history, scores and feedback (SQLite)."""
from mcp_servers._common import make_server, out, repo
from mcp_servers import tool_impl as t

mcp = make_server("ats", "Applicant tracking system backed by SQLite. Read and write jobs, candidates and applications.")


@mcp.tool()
def find_candidate_by_email(email: str) -> str:
    """Find a candidate by email address (case-insensitive)."""
    return out(t.find_candidate_by_email(repo(), email))


@mcp.tool()
def get_job(job_id: str) -> str:
    """Get one job with its required and preferred skills."""
    return out(t.get_job(repo(), job_id))


@mcp.tool()
def get_candidate(candidate_id: str) -> str:
    """Get one candidate profile."""
    return out(t.get_candidate(repo(), candidate_id))


@mcp.tool()
def get_resume_text(candidate_id: str) -> str:
    """Get the extracted text of the candidate's latest resume."""
    return out(t.get_resume_text(repo(), candidate_id))


@mcp.tool()
def get_application(application_id: str) -> str:
    """Get one application."""
    return out(t.get_application(repo(), application_id))


@mcp.tool()
def list_applications(job_id: str = "", candidate_id: str = "", status: str = "") -> str:
    """List applications, optionally filtered by job, candidate or status. Includes the latest match details."""
    return out(t.list_applications(repo(), job_id, candidate_id, status))


@mcp.tool()
def create_candidate(profile_json: str, is_demo: bool = False) -> str:
    """Create a candidate from a JSON profile. Returns duplicate_email if the email is already used."""
    return out(t.create_candidate(repo(), profile_json, is_demo))


@mcp.tool()
def update_candidate(candidate_id: str, profile_json: str) -> str:
    """Replace a candidate's profile fields with the JSON profile."""
    return out(t.update_candidate(repo(), candidate_id, profile_json))


@mcp.tool()
def add_resume(candidate_id: str, meta_json: str) -> str:
    """Store resume metadata and extracted text for a candidate."""
    return out(t.add_resume(repo(), candidate_id, meta_json))


@mcp.tool()
def create_application(candidate_id: str, job_id: str) -> str:
    """Create an application. A candidate can apply to a job only once."""
    return out(t.create_application(repo(), candidate_id, job_id))


@mcp.tool()
def update_application_status(application_id: str, new_status: str, reason: str, actor: str = "recruiter") -> str:
    """Change an application's status and record the reason in the history."""
    return out(t.update_application_status(repo(), application_id, new_status, reason, actor))


@mcp.tool()
def save_match_result(application_id: str, result_json: str) -> str:
    """Store the explainable match result for an application."""
    return out(t.save_match_result(repo(), application_id, result_json))


@mcp.tool()
def get_match_result(application_id: str) -> str:
    """Get the stored match result for an application."""
    return out(t.get_match_result(repo(), application_id))


@mcp.tool()
def save_feedback(interview_id: str, feedback_json: str) -> str:
    """Store structured interview feedback."""
    return out(t.save_feedback(repo(), interview_id, feedback_json))


if __name__ == "__main__":
    mcp.run(transport="stdio")
