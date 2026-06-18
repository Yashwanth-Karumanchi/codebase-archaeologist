import argparse
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from tools.gitTools import cleanupTempDir

from agents.qa import runQaLoop
from config import CACHE_ENABLED, OUTPUT_DIR, TEMP_DIR
from orchestrator import runAnalysis
from state import createInitialState
from tools.fileTools import writeJsonFile, writeTextFile
from tools.vectorStore import buildVectorStore, resetVectorStore
from tools.agentLogger import startAgentLogging, stopAgentLogging

console = Console()


def _buildParser() -> argparse.ArgumentParser:
    """Create CLI parser for Codebase Archaeologist."""

    parser = argparse.ArgumentParser(
        prog="Codebase Archaeologist",
        description="Analyze a GitHub repo with LangGraph agents.",
    )
    parser.add_argument(
        "repoUrl",
        nargs="?",
        help="GitHub repository URL to analyze.",
    )
    parser.add_argument(
        "--output",
        default=str(OUTPUT_DIR),
        help="Directory where generated outputs will be saved.",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Disable cached LLM responses.",
    )
    parser.add_argument(
        "--skip-qa",
        action="store_true",
        help="Do not start interactive Q&A after analysis.",
    )
    parser.add_argument(
        "--qa-only",
        help="Start Q&A from an existing repo output folder.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print extra run details.",
    )

    return parser


def _saveModelOutput(
    result: dict[str, object],
    stateKey: str,
    fileName: str,
    repoOutputDir: Path,
) -> None:
    """Save one Pydantic model output when present."""

    value = result.get(stateKey)

    if value is not None and hasattr(value, "model_dump"):
        writeJsonFile(repoOutputDir / fileName, value.model_dump())


def _indexVectorStore(result: dict[str, object]) -> int:
    """Build ChromaDB index for Q&A."""

    ingestion = result.get("ingestion")
    repoHash = str(result["repoHash"])

    if ingestion is None:
        return 0

    resetVectorStore(repoHash)

    return buildVectorStore(
        repoPath=ingestion.repoPath,
        repoHash=repoHash,
        fileManifest=ingestion.fileManifest,
    )


def _saveOutputs(
    result: dict[str, object],
    outputDir: str,
    indexedChunks: int,
) -> Path:
    """Save all generated outputs."""

    repoName = str(result["repoName"])
    repoOutputDir = Path(outputDir) / repoName

    _saveModelOutput(result, "ingestion", "ingestion.json", repoOutputDir)
    _saveModelOutput(result, "architecture", "architecture.json", repoOutputDir)
    _saveModelOutput(result, "gitArchaeology", "git_summary.json", repoOutputDir)
    _saveModelOutput(result, "dependencies", "dependency_audit.json", repoOutputDir)
    _saveModelOutput(result, "testCoverage", "test_coverage.json", repoOutputDir)
    _saveModelOutput(result, "businessLogic", "business_logic.json", repoOutputDir)
    _saveModelOutput(result, "debt", "debt_registry.json", repoOutputDir)
    _saveModelOutput(result, "risk", "risk_heatmap.json", repoOutputDir)

    report = result.get("report")

    if isinstance(report, str):
        writeTextFile(repoOutputDir / "report.md", report)

    writeJsonFile(
        repoOutputDir / "run_metadata.json",
        {
            "repoName": repoName,
            "repoHash": str(result["repoHash"]),
            "repoPath": str(result["repoPath"]),
            "indexedChunks": indexedChunks,
            "completedAgents": list(result["completedAgents"]),
            "cacheHits": list(result["cacheHits"]),
        },
    )

    return repoOutputDir


def _printSummary(
    result: dict[str, object],
    repoOutputDir: Path,
    indexedChunks: int,
) -> None:
    """Print a polished run summary."""

    table = Table(title="Codebase Archaeologist Summary")
    table.add_column("Field")
    table.add_column("Value")

    table.add_row("Repo", str(result["repoName"]))
    table.add_row("Completed agents", ", ".join(result["completedAgents"]))
    table.add_row("Cache hits", ", ".join(result["cacheHits"]) or "none")
    table.add_row("Indexed chunks", str(indexedChunks))
    table.add_row("Report", str(repoOutputDir / "report.md"))
    table.add_row("Output folder", str(repoOutputDir))

    console.print(table)


def _runAnalysisMode(args: argparse.Namespace) -> None:
    """Run full analysis mode with agent-only CLI logs."""

    if not args.repoUrl:
        raise ValueError("repoUrl is required unless --qa-only is used.")

    state = createInitialState(
        repoUrl=args.repoUrl,
        outputDir=args.output,
        useCache=CACHE_ENABLED and not args.no_cache,
    )

    result = None

    try:
        startAgentLogging()

        try:
            result = runAnalysis(state)
        finally:
            stopAgentLogging()

        indexedChunks = _indexVectorStore(result)
        repoOutputDir = _saveOutputs(result, args.output, indexedChunks)

        print(f"Report saved to: {repoOutputDir / 'report.md'}")

        if not args.skip_qa:
            runQaLoop(
                repoOutputDir=repoOutputDir,
                useCache=CACHE_ENABLED and not args.no_cache,
            )

    finally:
        cleanupTempDir(TEMP_DIR)


def main() -> None:
    """Run Codebase Archaeologist."""

    parser = _buildParser()
    args = parser.parse_args()

    if args.qa_only:
        runQaLoop(
            repoOutputDir=Path(args.qa_only),
            useCache=CACHE_ENABLED and not args.no_cache,
        )
        return

    _runAnalysisMode(args)


if __name__ == "__main__":
    main()