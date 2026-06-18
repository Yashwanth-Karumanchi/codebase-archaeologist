import json
from datetime import datetime, timezone
from pathlib import Path
from tools.promptTools import renderPrompt

from config import PROMPTS_DIR
from state import ArchaeologistState
from tools.fileTools import readProjectTextFile, writeTextFile
from tools.llm import callLlm
from tools.agentLogger import logAgentCall


def _dumpModel(value: object) -> object:
    """Convert Pydantic models to dictionaries for prompt context."""

    if hasattr(value, "model_dump"):
        return value.model_dump()

    return value


def _buildAgentOutputs(state: ArchaeologistState) -> dict[str, object]:
    """Collect all previous agent outputs for report synthesis."""

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "repoName": state["repoName"],
        "ingestion": _dumpModel(state["ingestion"]),
        "architecture": _dumpModel(state["architecture"]),
        "gitArchaeology": _dumpModel(state["gitArchaeology"]),
        "dependencies": _dumpModel(state["dependencies"]),
        "testCoverage": _dumpModel(state["testCoverage"]),
        "businessLogic": _dumpModel(state["businessLogic"]),
        "debt": _dumpModel(state["debt"]),
        "risk": _dumpModel(state["risk"]),
    }


def _saveReport(state: ArchaeologistState, report: str) -> None:
    """Save Markdown report to output repo directory."""

    outputPath = Path(state["outputDir"]) / state["repoName"] / "report.md"
    writeTextFile(outputPath, report)


def runOnboardingReportAgent(state: ArchaeologistState) -> dict[str, object]:
    """Generate the final Markdown onboarding report."""

    logAgentCall("Onboarding Report", "collect agent outputs")
    promptTemplate = readProjectTextFile(PROMPTS_DIR / "onboardingReport.md")
    prompt = renderPrompt(
        promptTemplate,
        {
            "repoName": state["repoName"],
            "agentOutputs": json.dumps(_buildAgentOutputs(state), indent=2),
        },
    )

    response = callLlm(
        prompt=prompt,
        repoHash=state["repoHash"],
        agentName="onboardingReport",
        useCache=state["useCache"],
    )

    logAgentCall("Onboarding Report", "save report.md")
    _saveReport(state, response.text)

    return {
        "report": response.text,
        "completedAgents": ["onboardingReport"],
        "cacheHits": ["onboardingReport"] if response.cacheHit else [],
    }