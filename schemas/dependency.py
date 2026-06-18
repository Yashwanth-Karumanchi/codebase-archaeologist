from typing import Any

from pydantic import BaseModel, Field, field_validator


class DependencyFinding(BaseModel):
    """Dependency name and version metadata."""

    name: str = ""
    currentVersion: str = "unknown"
    ecosystem: str = "unknown"
    latestVersion: str | None = None
    lastReleaseDate: str | None = None


class CveFinding(BaseModel):
    """Known vulnerability finding."""

    package: str = ""
    cve: str = ""
    severity: str = "unknown"


class DependencyLlmResult(BaseModel):
    """LLM-written dependency health prioritization."""

    healthScore: float = 0.0
    priorityUpdates: list[str] = Field(default_factory=list)
    summary: str = ""

    @field_validator("healthScore", mode="before")
    @classmethod
    def normalizeHealthScore(cls, value: Any) -> float:
        """Clamp dependency health score between 0 and 1."""

        return _clamp01(value)

    @field_validator("priorityUpdates", mode="before")
    @classmethod
    def normalizePriorityUpdates(cls, value: Any) -> list[str]:
        """Normalize priority updates into a list."""

        return _toStringList(value)

    @field_validator("summary", mode="before")
    @classmethod
    def normalizeSummary(cls, value: Any) -> str:
        """Normalize summary into a string."""

        if value is None:
            return ""

        return str(value)


class DependencyResult(BaseModel):
    """Dependency audit output."""

    totalDependencies: int = 0
    outdated: list[str] = Field(default_factory=list)
    abandoned: list[str] = Field(default_factory=list)
    cves: list[CveFinding] = Field(default_factory=list)
    healthScore: float = 0.0
    priorityUpdates: list[str] = Field(default_factory=list)
    summary: str = ""


def _toStringList(value: Any) -> list[str]:
    """Normalize unknown output into a string list."""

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


def _clamp01(value: Any) -> float:
    """Convert value to float and clamp to 0-1."""

    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0

    return max(0.0, min(1.0, number))