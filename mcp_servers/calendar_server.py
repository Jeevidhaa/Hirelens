"""Calendar MCP server: availability, conflict-free booking, rescheduling and cancelling (SQLite)."""
from mcp_servers._common import make_server, out, repo
from mcp_servers import tool_impl as t

mcp = make_server("calendar", "Interview calendar. Refuses bookings that overlap for the interviewer or the candidate.")


@mcp.tool()
def check_availability(interviewer: str, start_iso: str, duration_minutes: int, candidate_id: str = "",
                       ignore_interview_id: str = "") -> str:
    """Check whether the interviewer (and optionally the candidate) is free for the slot."""
    return out(t.check_availability(repo(), interviewer, start_iso, duration_minutes, candidate_id, ignore_interview_id))


@mcp.tool()
def suggest_slots(interviewer: str, day_iso: str, duration_minutes: int) -> str:
    """Suggest free 30-minute-step slots for the interviewer on a day (09:00 to 18:00)."""
    return out(t.suggest_slots(repo(), interviewer, day_iso, duration_minutes))


@mcp.tool()
def book_interview(application_id: str, interviewer: str, start_iso: str, duration_minutes: int,
                   mode: str, notes: str = "") -> str:
    """Book an interview. Refused if it overlaps another booking for the interviewer or the candidate."""
    return out(t.book_interview(repo(), application_id, interviewer, start_iso, duration_minutes, mode, notes))


@mcp.tool()
def reschedule_interview(interview_id: str, interviewer: str, start_iso: str, duration_minutes: int,
                         mode: str, notes: str = "") -> str:
    """Move an interview. The interview ignores itself when checking overlaps."""
    return out(t.reschedule_interview(repo(), interview_id, interviewer, start_iso, duration_minutes, mode, notes))


@mcp.tool()
def cancel_interview(interview_id: str) -> str:
    """Cancel an interview, freeing the slot."""
    return out(t.cancel_interview(repo(), interview_id))


@mcp.tool()
def complete_interview(interview_id: str) -> str:
    """Mark an interview as completed."""
    return out(t.complete_interview(repo(), interview_id))


@mcp.tool()
def get_interview(interview_id: str) -> str:
    """Get one interview with candidate, job and feedback count."""
    return out(t.get_interview(repo(), interview_id))


@mcp.tool()
def list_interviews(interviewer: str = "", candidate_id: str = "", status: str = "") -> str:
    """List interviews, optionally filtered."""
    return out(t.list_interviews(repo(), interviewer, candidate_id, status))


if __name__ == "__main__":
    mcp.run(transport="stdio")
