from datetime import datetime
from pydantic import BaseModel, Field


class FileReference(BaseModel):
    """A safe reference to a file inside the cloned repository."""

    path: str
    startLine: int | None = None
    endLine: int | None = None


class LlmCacheRecord(BaseModel):
    """Local cache record for one deterministic LLM request."""

    agentName: str
    promptHash: str
    modelName: str
    responseText: str
    createdAt: datetime = Field(default_factory=datetime.utcnow)


class AgentError(BaseModel):
    """Structured error record added to graph state."""

    agentName: str
    message: str