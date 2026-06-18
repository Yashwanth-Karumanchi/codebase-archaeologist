from pydantic import BaseModel


class ReportResult(BaseModel):
    """Markdown report wrapper for future structured report metadata."""

    markdown: str