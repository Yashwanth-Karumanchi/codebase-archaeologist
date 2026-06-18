from pydantic import BaseModel


class QaMessage(BaseModel):
    """One message in the terminal Q&A conversation."""

    role: str
    content: str