import json
from tools.promptTools import renderPrompt

from config import (
    PROMPTS_DIR,
    RISK_CHURN_WEIGHT,
    RISK_COUPLING_WEIGHT,
    RISK_DEBT_WEIGHT,
    RISK_TEST_GAP_WEIGHT,
    TOP_RISK_MODULE_LIMIT,
)
from schemas import RiskLlmResult, RiskResult
from state import ArchaeologistState
from tools.fileTools import readProjectTextFile
from tools.llm import callStructuredLlm
from tools.agentLogger import logAgentCall


def _normalize(value: float) -> float:
    """Clamp a score to the normalized risk range."""

    return max(0.0, min(1.0, round(value, 4)))


def _buildDebtScores(state: ArchaeologistState) -> dict[str, float]:
    """Convert debt findings into per-file debt signals."""

    debt = state["debt"]

    if debt is None:
        return {}

    rawScores: dict[str, float] = {}

    for todo in debt.todos:
        rawScores[todo.file] = rawScores.get(todo.file, 0.0) + 0.2

    for function in debt.largeFunctions:
        rawScores[function.file] = rawScores.get(function.file, 0.0) + 0.3

    for hotspot in debt.complexityHotspots:
        rawScores[hotspot.file] = rawScores.get(hotspot.file, 0.0) + 0.4

    maxScore = max(rawScores.values(), default=1.0)

    return {
        filePath: _normalize(score / maxScore)
        for filePath, score in rawScores.items()
    }


def _buildCoverageSignals(state: ArchaeologistState) -> dict[str, float]:
    """Return 1 for files with mapped tests, 0 otherwise."""

    testCoverage = state["testCoverage"]

    if testCoverage is None:
        return {}

    return {
        filePath: 1.0
        for filePath in testCoverage.filesWithTests
    }


def _collectRiskFiles(state: ArchaeologistState) -> list[str]:
    """Collect all files seen by risk inputs."""

    files = set()
    architecture = state["architecture"]
    gitArchaeology = state["gitArchaeology"]

    if architecture is not None:
        files.update(architecture.centralityScores.keys())

    if gitArchaeology is not None:
        files.update(gitArchaeology.churnScores.keys())

    return sorted(files)


def _calculateRiskHeatmap(state: ArchaeologistState) -> dict[str, float]:
    """Compute composite risk using churn, coupling, debt, and test gap."""

    architecture = state["architecture"]
    gitArchaeology = state["gitArchaeology"]

    if architecture is None or gitArchaeology is None:
        raise ValueError("Risk requires architecture and git archaeology.")

    debtScores = _buildDebtScores(state)
    coverageSignals = _buildCoverageSignals(state)
    heatmap: dict[str, float] = {}

    for filePath in _collectRiskFiles(state):
        churn = gitArchaeology.churnScores.get(filePath, 0.0)
        coupling = architecture.centralityScores.get(filePath, 0.0)
        debt = debtScores.get(filePath, 0.0)
        testCoverage = coverageSignals.get(filePath, 0.0)
        testGap = 1.0 - testCoverage

        # Weighted composite from the project plan. The last term is implemented
        # as test gap impact so the total remains normalized between 0 and 1.
        risk = (
            churn * RISK_CHURN_WEIGHT
            + coupling * RISK_COUPLING_WEIGHT
            + debt * RISK_DEBT_WEIGHT
            + testGap * RISK_TEST_GAP_WEIGHT
        )

        heatmap[filePath] = _normalize(risk)

    return dict(
        sorted(
            heatmap.items(),
            key=lambda item: item[1],
            reverse=True,
        )
    )


def runRiskAgent(state: ArchaeologistState) -> dict[str, object]:
    """Compute risk heatmap and ask LLM for risk explanation."""

    logAgentCall("Debt Detection", "scan TODOs, complexity, dead code")
    riskHeatmap = _calculateRiskHeatmap(state)
    topRisk = dict(list(riskHeatmap.items())[:TOP_RISK_MODULE_LIMIT])

    promptTemplate = readProjectTextFile(PROMPTS_DIR / "risk.md")
    prompt = renderPrompt(
        promptTemplate,
        {
            "riskEvidence": json.dumps(
                {
                    "topRisk": topRisk,
                    "gitDangerZones": state["gitArchaeology"].dangerZones
                    if state["gitArchaeology"]
                    else [],
                    "untestedCritical": state["testCoverage"].untestedCritical
                    if state["testCoverage"]
                    else [],
                    "debtSummary": state["debt"].debtSummary if state["debt"] else "",
                },
                indent=2,
            ),
        },
    )

    logAgentCall("Risk", "llm.callStructuredLlm(risk)")
    llmResult, cacheHit = callStructuredLlm(
        prompt=prompt,
        repoHash=state["repoHash"],
        agentName="risk",
        schemaType=RiskLlmResult,
        useCache=state["useCache"],
    )

    result = RiskResult(
        riskHeatmap=riskHeatmap,
        topDangers=llmResult.topDangers,
        mostDangerousChange=llmResult.mostDangerousChange,
        safeZones=llmResult.safeZones,
    )

    return {
        "risk": result,
        "completedAgents": ["risk"],
        "cacheHits": ["risk"] if cacheHit else [],
    }