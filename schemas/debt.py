from typing import Any

from pydantic import BaseModel, Field, field_validator


class TodoFinding(BaseModel):
    """TODO-like marker found in source code."""

    file: str = ""
    line: int = 0
    text: str = ""
    severity: str = "unknown"


class LargeFunctionFinding(BaseModel):
    """Function that exceeds the configured line threshold."""

    file: str = ""
    function: str = ""
    lines: int = 0
    severity: str = "unknown"


class ComplexityHotspot(BaseModel):
    """Cyclomatic complexity hotspot from radon."""

    file: str = ""
    function: str = ""
    complexity: int = 0
    line: int = 0


class DebtResult(BaseModel):
    """Technical debt registry and summary."""

    todos: list[TodoFinding] = Field(default_factory=list)
    largeFunctions: list[LargeFunctionFinding] = Field(default_factory=list)
    deadCode: list[str] = Field(default_factory=list)
    commentedOutCode: list[str] = Field(default_factory=list)
    complexityHotspots: list[ComplexityHotspot] = Field(default_factory=list)
    totalDebtScore: float = 0.0
    debtSummary: str = ""

    @field_validator("todos", mode="before")
    @classmethod
    def normalizeTodos(cls, value: Any) -> list[dict[str, object]]:
        """Normalize TODO findings."""

        return _normalizeFindingList(value, defaultKey="text")

    @field_validator("largeFunctions", mode="before")
    @classmethod
    def normalizeLargeFunctions(cls, value: Any) -> list[dict[str, object]]:
        """Normalize large function findings."""

        return _normalizeFindingList(value, defaultKey="function")

    @field_validator("complexityHotspots", mode="before")
    @classmethod
    def normalizeComplexityHotspots(cls, value: Any) -> list[dict[str, object]]:
        """Normalize complexity hotspot findings."""

        return _normalizeFindingList(value, defaultKey="function")

    @field_validator("deadCode", "commentedOutCode", mode="before")
    @classmethod
    def normalizeStringList(cls, value: Any) -> list[str]:
        """Normalize string-list debt fields."""

        return _toStringList(value)

    @field_validator("totalDebtScore", mode="before")
    @classmethod
    def normalizeDebtScore(cls, value: Any) -> float:
        """Clamp debt score between 0 and 1."""

        return _clamp01(value)

    @field_validator("debtSummary", mode="before")
    @classmethod
    def normalizeSummary(cls, value: Any) -> str:
        """Normalize summary into text."""

        if value is None:
            return ""

        return str(value)


def _normalizeFindingList(value: Any, defaultKey: str) -> list[dict[str, object]]:
    """Normalize LLM finding output into list of dicts."""

    if value is None:
        return []

    if isinstance(value, list):
        normalized = []

        for index, item in enumerate(value):
            if isinstance(item, dict):
                normalized.append(item)
            else:
                normalized.append(
                    {
                        "file": "unknown",
                        defaultKey: str(item),
                        "line": 0,
                        "severity": "unknown",
                    }
                )

        return normalized

    if isinstance(value, dict):
        return [
            {
                "file": str(key),
                defaultKey: str(detail),
                "line": 0,
                "severity": "unknown",
            }
            for key, detail in value.items()
        ]

    return [
        {
            "file": "unknown",
            defaultKey: str(value),
            "line": 0,
            "severity": "unknown",
        }
    ]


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


def _clamp01(value: Any) -> float:
    """Convert value to float and clamp to 0-1."""

    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0

    return max(0.0, min(1.0, number))