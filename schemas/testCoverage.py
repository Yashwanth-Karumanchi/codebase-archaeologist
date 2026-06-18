from typing import Any

from pydantic import BaseModel, Field, field_validator


class TestCoverageLlmResult(BaseModel):
    """LLM assessment of test quality."""

    testQuality: dict[str, str] = Field(default_factory=dict)
    coverageSummary: str = ""

    @field_validator("testQuality", mode="before")
    @classmethod
    def normalizeTestQuality(cls, value: Any) -> dict[str, str]:
        """Normalize LLM output into a file-to-quality dictionary."""

        if value is None:
            return {}

        if isinstance(value, dict):
            return {
                str(fileName): str(quality)
                for fileName, quality in value.items()
            }

        if isinstance(value, list):
            normalizedQuality: dict[str, str] = {}

            for index, item in enumerate(value):
                if isinstance(item, dict):
                    fileName = (
                        item.get("file")
                        or item.get("testFile")
                        or item.get("path")
                        or item.get("name")
                        or f"test_{index}"
                    )
                    assessment = (
                        item.get("quality")
                        or item.get("assessment")
                        or item.get("summary")
                        or item.get("reason")
                        or str(item)
                    )
                    normalizedQuality[str(fileName)] = str(assessment)
                else:
                    normalizedQuality[f"test_{index}"] = str(item)

            return normalizedQuality

        return {"general": str(value)}

    @field_validator("coverageSummary", mode="before")
    @classmethod
    def normalizeCoverageSummary(cls, value: Any) -> str:
        """Normalize LLM summary into a string."""

        if value is None:
            return ""

        return str(value)


class TestCoverageResult(BaseModel):
    """Test coverage and quality findings."""

    totalSourceFiles: int = 0
    filesWithTests: list[str] = Field(default_factory=list)
    coverageRatio: float = 0.0
    untestedCritical: list[str] = Field(default_factory=list)
    testQuality: dict[str, str] = Field(default_factory=dict)
    coverageSummary: str = ""