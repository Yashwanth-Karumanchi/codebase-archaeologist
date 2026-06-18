from typing import Any

from pydantic import BaseModel, Field, field_validator


class ArchitectureLlmResult(BaseModel):
    """LLM-produced architecture interpretation."""

    layers: dict[str, list[str]] = Field(default_factory=dict)
    architectureSummary: str = ""
    entryFlow: str = ""

    @field_validator("layers", mode="before")
    @classmethod
    def normalizeLayers(cls, value: Any) -> dict[str, list[str]]:
        """Normalize architecture layers into layer-to-path-list mapping."""

        if value is None:
            return {}

        if isinstance(value, dict):
            normalized: dict[str, list[str]] = {}

            for layerName, files in value.items():
                if isinstance(files, list):
                    normalized[str(layerName)] = [str(filePath) for filePath in files]
                elif isinstance(files, dict):
                    normalized[str(layerName)] = [str(key) for key in files.keys()]
                else:
                    normalized[str(layerName)] = [str(files)]

            return normalized

        if isinstance(value, list):
            return {
                "layeredComponents": [str(item) for item in value],
            }

        return {"summary": [str(value)]}

    @field_validator("architectureSummary", "entryFlow", mode="before")
    @classmethod
    def normalizeText(cls, value: Any) -> str:
        """Normalize text fields into strings."""

        if value is None:
            return ""

        return str(value)


class ArchitectureResult(BaseModel):
    """Architecture facts from static analysis and one LLM synthesis."""

    layers: dict[str, list[str]] = Field(default_factory=dict)
    godFiles: list[str] = Field(default_factory=list)
    circularDeps: list[str] = Field(default_factory=list)
    centralityScores: dict[str, float] = Field(default_factory=dict)
    architectureSummary: str = ""
    entryFlow: str = ""
    dependencyGraph: dict[str, list[str]] = Field(default_factory=dict)