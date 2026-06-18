from typing import Any

from pydantic import BaseModel, Field, field_validator


class TopDanger(BaseModel):
    """Plain-English explanation for a high-risk module."""

    module: str = ""
    score: float = 0.0
    reason: str = ""


class RiskLlmResult(BaseModel):
    """LLM explanation of risk hotspots."""

    topDangers: list[TopDanger] = Field(default_factory=list)
    mostDangerousChange: str = ""
    safeZones: list[str] = Field(default_factory=list)

    @field_validator("topDangers", mode="before")
    @classmethod
    def normalizeTopDangers(cls, value: Any) -> list[dict[str, object]]:
        """Normalize top danger output into a list of objects."""

        if value is None:
            return []

        if isinstance(value, list):
            return [
                _normalizeDangerItem(item, index)
                for index, item in enumerate(value)
            ]

        if isinstance(value, dict):
            normalized: list[dict[str, object]] = []

            for module, detail in value.items():
                if isinstance(detail, dict):
                    normalized.append(
                        {
                            "module": str(
                                detail.get("module")
                                or detail.get("file")
                                or detail.get("path")
                                or module
                            ),
                            "score": _safeFloat(detail.get("score", 0.0)),
                            "reason": str(
                                detail.get("reason")
                                or detail.get("explanation")
                                or detail.get("summary")
                                or detail
                            ),
                        }
                    )
                else:
                    normalized.append(
                        {
                            "module": str(module),
                            "score": 0.0,
                            "reason": str(detail),
                        }
                    )

            return normalized

        return [
            {
                "module": "general",
                "score": 0.0,
                "reason": str(value),
            }
        ]

    @field_validator("mostDangerousChange", mode="before")
    @classmethod
    def normalizeMostDangerousChange(cls, value: Any) -> str:
        """Normalize dangerous change explanation into a string."""

        if value is None:
            return ""

        return str(value)

    @field_validator("safeZones", mode="before")
    @classmethod
    def normalizeSafeZones(cls, value: Any) -> list[str]:
        """Normalize safe zones into a list of strings."""

        return _toStringList(value)


class RiskResult(BaseModel):
    """Composite module risk heatmap."""

    riskHeatmap: dict[str, float] = Field(default_factory=dict)
    topDangers: list[TopDanger] = Field(default_factory=list)
    mostDangerousChange: str = ""
    safeZones: list[str] = Field(default_factory=list)


def _normalizeDangerItem(item: Any, index: int) -> dict[str, object]:
    """Normalize one top danger item."""

    if isinstance(item, dict):
        module = (
            item.get("module")
            or item.get("file")
            or item.get("path")
            or f"unknown_{index}"
        )
        reason = (
            item.get("reason")
            or item.get("explanation")
            or item.get("summary")
            or str(item)
        )

        return {
            "module": str(module),
            "score": _safeFloat(item.get("score", 0.0)),
            "reason": str(reason),
        }

    return {
        "module": f"unknown_{index}",
        "score": 0.0,
        "reason": str(item),
    }


def _toStringList(value: Any) -> list[str]:
    """Normalize unknown output into a string list."""

    if value is None:
        return []

    if isinstance(value, list):
        return [str(item) for item in value]

    if isinstance(value, dict):
        return [str(key) for key in value.keys()]

    return [str(value)]


def _safeFloat(value: Any) -> float:
    """Convert unknown score value into a float."""

    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0