from pathlib import Path

from config import ENTRY_POINT_NAMES, TEMP_DIR
from schemas import IngestionResult
from state import ArchaeologistState
from tools.fileTools import (
    buildFileManifest,
    findConfigFiles,
    findTestDirs,
    readTextFile,
)
from tools.gitTools import cloneRepo
from tools.agentLogger import logAgentCall


def _calculateLanguageRatios(
    manifestItems: list[object],
) -> dict[str, float]:
    """Calculate language percentages by lines of code."""

    lineTotals: dict[str, int] = {}

    for item in manifestItems:
        lineTotals[item.language] = lineTotals.get(item.language, 0) + item.lineCount

    totalLines = sum(lineTotals.values())

    if totalLines == 0:
        return {}

    return {
        language: round(lineCount / totalLines, 4)
        for language, lineCount in sorted(lineTotals.items())
    }


def _getPrimaryLanguage(languages: dict[str, float]) -> str:
    """Return the language with the largest share."""

    if not languages:
        return "Unknown"

    return max(languages.items(), key=lambda item: item[1])[0]


def _findEntryPoints(filePaths: list[str]) -> list[str]:
    """Find common entry point files from the plan."""

    return sorted([
        filePath
        for filePath in filePaths
        if Path(filePath).name in ENTRY_POINT_NAMES
    ])


def _detectFrameworks(repoPath: str, configFiles: list[str]) -> list[str]:
    """Detect frameworks by reading known dependency files."""

    frameworks = set()

    for configFile in configFiles:
        text = readTextFile(repoPath, configFile, maxChars=50_000).lower()

        if "fastapi" in text:
            frameworks.add("FastAPI")
        if "django" in text:
            frameworks.add("Django")
        if "flask" in text:
            frameworks.add("Flask")
        if "pydantic" in text:
            frameworks.add("Pydantic")
        if "sqlalchemy" in text:
            frameworks.add("SQLAlchemy")
        if "react" in text:
            frameworks.add("React")
        if "angular" in text:
            frameworks.add("Angular")
        if "express" in text:
            frameworks.add("Express")
        if "spring" in text:
            frameworks.add("Spring")

    return sorted(frameworks)


def runIngestionAgent(state: ArchaeologistState) -> dict[str, object]:
    """Clone the repo and collect repository facts without LLM calls."""
    logAgentCall("Ingestion", "gitTools.cloneRepo()")
    cloneResult = cloneRepo(
        repoUrl=state["repoUrl"],
        tempDir=TEMP_DIR,
    )
    
    logAgentCall("Ingestion", "gitTools.cloneRepo()")
    manifestItems = buildFileManifest(cloneResult.repoPath)
    filePaths = [item.path for item in manifestItems]
    languages = _calculateLanguageRatios(manifestItems)
    configFiles = findConfigFiles(filePaths)

    logAgentCall("Ingestion", "gitTools.cloneRepo()")
    ingestion = IngestionResult(
        repoName=cloneResult.repoName,
        primaryLanguage=_getPrimaryLanguage(languages),
        languages=languages,
        frameworks=_detectFrameworks(cloneResult.repoPath, configFiles),
        entryPoints=_findEntryPoints(filePaths),
        totalFiles=len(manifestItems),
        totalLines=sum(item.lineCount for item in manifestItems),
        testDirs=findTestDirs(filePaths),
        configFiles=configFiles,
        fileManifest=manifestItems,
        repoPath=cloneResult.repoPath,
    )

    return {
        "repoPath": cloneResult.repoPath,
        "repoName": cloneResult.repoName,
        "repoHash": cloneResult.repoHash,
        "ingestion": ingestion,
        "completedAgents": ["ingestion"],
    }