from pydantic import BaseModel, Field


class FileManifestItem(BaseModel):
    """Represents one readable file discovered during ingestion."""

    path: str
    extension: str = ""
    sizeBytes: int = 0
    lineCount: int = 0
    language: str = "Other"


class IngestionResult(BaseModel):
    """Repository facts produced by the ingestion agent."""

    repoName: str
    primaryLanguage: str = "Unknown"
    languages: dict[str, float] = Field(default_factory=dict)
    frameworks: list[str] = Field(default_factory=list)
    entryPoints: list[str] = Field(default_factory=list)
    totalFiles: int = 0
    totalLines: int = 0
    testDirs: list[str] = Field(default_factory=list)
    configFiles: list[str] = Field(default_factory=list)
    fileManifest: list[FileManifestItem] = Field(default_factory=list)
    repoPath: str = ""