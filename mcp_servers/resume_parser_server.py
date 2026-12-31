"""Resume Parser MCP server. Run by the app over stdio; you can also run it alone: python mcp_servers/resume_parser_server.py"""
from mcp_servers._common import make_server, out, repo
from mcp_servers import tool_impl as t

mcp = make_server("resume-parser", "Extract text from PDF, DOCX and TXT resumes and parse them into a profile.")


@mcp.tool()
def extract_resume_text(file_name: str, content_base64: str) -> str:
    """Extract text from a resume file. content_base64 is the file bytes, base64 encoded. Scanned PDFs report needs_ocr."""
    return out(t.extract_resume_text(None, file_name, content_base64))


@mcp.tool()
def parse_resume_text(text: str) -> str:
    """Parse resume text into name, email, phone, skills, education, experience and organisations. Unknown stays empty."""
    return out(t.parse_resume_text(None, text))


if __name__ == "__main__":
    mcp.run(transport="stdio")
