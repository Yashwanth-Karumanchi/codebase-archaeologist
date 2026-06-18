from operator import add
from typing import Annotated, TypedDict

from schemas import (
    ArchitectureResult,
    BusinessLogicResult,
    DebtResult,
    DependencyResult,
    GitArchaeologyResult,
    IngestionResult,
    RiskResult,
    TestCoverageResult,
)


class ArchaeologistState(TypedDict):
    """Single source of truth passed through LangGraph."""

    repoUrl: str
    repoPath: str
    repoName: str
    repoHash: str
    outputDir: str
    useCache: bool

    ingestion: IngestionResult | None
    architecture: ArchitectureResult | None
    gitArchaeology: GitArchaeologyResult | None
    businessLogic: BusinessLogicResult | None
    debt: DebtResult | None
    risk: RiskResult | None
    dependencies: DependencyResult | None
    testCoverage: TestCoverageResult | None
    report: str | None

    errors: Annotated[list[str], add]
    completedAgents: Annotated[list[str], add]
    cacheHits: Annotated[list[str], add]


def createInitialState(
    repoUrl: str,
    outputDir: str,
    useCache: bool,
) -> ArchaeologistState:
    """Create the initial graph state before any agent runs."""

    return {
        "repoUrl": repoUrl,
        "repoPath": "",
        "repoName": "",
        "repoHash": "",
        "outputDir": outputDir,
        "useCache": useCache,
        "ingestion": None,
        "architecture": None,
        "gitArchaeology": None,
        "businessLogic": None,
        "debt": None,
        "risk": None,
        "dependencies": None,
        "testCoverage": None,
        "report": None,
        "errors": [],
        "completedAgents": [],
        "cacheHits": [],
    }