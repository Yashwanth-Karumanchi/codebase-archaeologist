import json

from config import PROMPTS_DIR
from schemas import ArchitectureLlmResult, ArchitectureResult
from state import ArchaeologistState
from tools.astTools import (
    buildDependencyGraph,
    calculatePageRankCentrality,
    findCircularDependencies,
    findGodFiles,
)
from tools.fileTools import readProjectTextFile
from tools.llm import callStructuredLlm
from tools.promptTools import renderPrompt
from tools.agentLogger import logAgentCall


def _buildFileTreeSummary(state: ArchaeologistState) -> str:
    """Create the compact file tree summary sent to the architecture prompt."""

    ingestion = state["ingestion"]

    if ingestion is None:
        return ""

    lines = [
        f"{item.path} | {item.language} | {item.lineCount} lines"
        for item in ingestion.fileManifest
    ]

    return "\n".join(lines)


def runArchitectureAgent(state: ArchaeologistState) -> dict[str, object]:
    """Analyze dependency structure and ask the LLM for architecture layers."""

    ingestion = state["ingestion"]

    if ingestion is None:
        raise ValueError("Architecture agent requires ingestion result.")
    
    logAgentCall("Architecture", "astTools.buildDependencyGraph()")

    dependencyGraph = buildDependencyGraph(
        repoPath=ingestion.repoPath,
        fileManifest=ingestion.fileManifest,
    )
    
    logAgentCall("Architecture", "astTools.calculatePageRankCentrality()")
    centralityScores = calculatePageRankCentrality(dependencyGraph)
    promptTemplate = readProjectTextFile(PROMPTS_DIR / "architecture.md")

    prompt = renderPrompt(
        promptTemplate,
        {
            "fileTree": _buildFileTreeSummary(state),
            "dependencyGraph": json.dumps(dependencyGraph, indent=2),
            "centralityScores": json.dumps(centralityScores, indent=2),
        },
    )

    logAgentCall("Architecture", "llm.callStructuredLlm(architecture)")
    llmResult, cacheHit = callStructuredLlm(
        prompt=prompt,
        repoHash=state["repoHash"],
        agentName="architecture",
        schemaType=ArchitectureLlmResult,
        useCache=state["useCache"],
    )

    logAgentCall("Architecture", "build ArchitectureResult")
    architecture = ArchitectureResult(
        layers=llmResult.layers,
        godFiles=findGodFiles(dependencyGraph),
        circularDeps=findCircularDependencies(dependencyGraph),
        centralityScores=centralityScores,
        architectureSummary=llmResult.architectureSummary,
        entryFlow=llmResult.entryFlow,
        dependencyGraph=dependencyGraph,
    )

    cacheHits = state["cacheHits"] + (["architecture"] if cacheHit else [])

    return {
        "architecture": architecture,
        "completedAgents": ["architecture"],
        "cacheHits": ["architecture"] if cacheHit else [],
    }