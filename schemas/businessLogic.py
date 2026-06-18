from typing import Any

from pydantic import BaseModel, Field, field_validator


class BusinessRuleExtraction(BaseModel):
    """First-pass extraction of business rules from core files."""

    businessRules: list[str] = Field(default_factory=list)
    evidenceFiles: list[str] = Field(default_factory=list)

    @field_validator("businessRules", "evidenceFiles", mode="before")
    @classmethod
    def normalizeStringList(cls, value: Any) -> list[str]:
        """Normalize rule and evidence fields into string lists."""

        return _toStringList(value)


class BusinessLogicResult(BaseModel):
    """Domain-level interpretation of what the system does."""

    domain: str = ""
    coreEntities: list[str] = Field(default_factory=list)
    businessRules: list[str] = Field(default_factory=list)
    coreWorkflows: list[str] = Field(default_factory=list)
    domainGlossary: dict[str, str] = Field(default_factory=dict)

    @field_validator("domain", mode="before")
    @classmethod
    def normalizeDomain(cls, value: Any) -> str:
        """Normalize domain into a string."""

        if value is None:
            return ""

        return str(value)

    @field_validator("coreEntities", "businessRules", "coreWorkflows", mode="before")
    @classmethod
    def normalizeStringList(cls, value: Any) -> list[str]:
        """Normalize list-like fields into string lists."""

        return _toStringList(value)

    @field_validator("domainGlossary", mode="before")
    @classmethod
    def normalizeGlossary(cls, value: Any) -> dict[str, str]:
        """Normalize glossary output into a dictionary."""

        if value is None:
            return {}

        if isinstance(value, dict):
            return {
                str(key): str(detail)
                for key, detail in value.items()
            }

        if isinstance(value, list):
            return {
                f"term_{index}": str(item)
                for index, item in enumerate(value)
            }

        return {"general": str(value)}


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