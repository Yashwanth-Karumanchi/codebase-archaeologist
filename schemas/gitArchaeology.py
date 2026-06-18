from typing import Any

from pydantic import BaseModel, Field, field_validator


class CommitSummary(BaseModel):
    """Small commit record used for archaeology analysis."""

    commitHash: str = ""
    date: str = ""
    author: str = ""
    message: str = ""
    filesChanged: list[str] = Field(default_factory=list)
    linesChanged: int = 0


class RevertRecord(BaseModel):
    """Commit that appears to revert earlier work."""

    commitHash: str = ""
    message: str = ""


class GitDecisionLlmResult(BaseModel):
    """LLM summary of architectural or product decisions from commits."""

    keyDecisions: list[str] = Field(default_factory=list)

    @field_validator("keyDecisions", mode="before")
    @classmethod
    def normalizeKeyDecisions(cls, value: Any) -> list[str]:
        """Normalize decision output into a list of strings."""

        return _toStringList(value)


class GitDangerLlmResult(BaseModel):
    """LLM explanation of risky high-churn files."""

    dangerZones: list[str] = Field(default_factory=list)

    @field_validator("dangerZones", mode="before")
    @classmethod
    def normalizeDangerZones(cls, value: Any) -> list[str]:
        """Normalize danger zones into a list of file paths or descriptions."""

        return _toStringList(value)


class GitArchaeologyResult(BaseModel):
    """Commit history, churn, decision, and ownership analysis."""

    totalCommits: int = 0
    dateRange: str = "unknown"
    churnScores: dict[str, float] = Field(default_factory=dict)
    keyDecisions: list[str] = Field(default_factory=list)
    dangerZones: list[str] = Field(default_factory=list)
    revertHistory: list[RevertRecord] = Field(default_factory=list)
    contributorMap: dict[str, list[str]] = Field(default_factory=dict)
    significantCommits: list[CommitSummary] = Field(default_factory=list)


def _toStringList(value: Any) -> list[str]:
    """Normalize unknown LLM output into a string list."""

    if value is None:
        return []

    if isinstance(value, list):
        return [str(item) for item in value]

    if isinstance(value, dict):
        return [
            f"{key}: {detail}"
            for key, detail in value.items()
        ]

    return [str(value)]