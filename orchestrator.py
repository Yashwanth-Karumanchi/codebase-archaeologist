from langgraph.graph import END, StateGraph

from agents.architecture import runArchitectureAgent
from agents.businessLogic import runBusinessLogicAgent
from agents.debtDetection import runDebtDetectionAgent
from agents.dependency import runDependencyAgent
from agents.gitArchaeology import runGitArchaeologyAgent
from agents.ingestion import runIngestionAgent
from agents.onboardingReport import runOnboardingReportAgent
from agents.risk import runRiskAgent
from agents.testCoverage import runTestCoverageAgent
from state import ArchaeologistState
from tools.agentLogger import agentNode


def buildDay11Graph() -> object:
    """Build full graph through onboarding report generation."""

    graph = StateGraph(ArchaeologistState)

    graph.add_node(
        "ingestion",
        agentNode(
            "Ingestion",
            "cloning and scanning repository",
            runIngestionAgent,
        ),
    )

    graph.add_node(
        "architecture",
        agentNode(
            "Architecture",
            "analyzing dependency structure",
            runArchitectureAgent,
        ),
    )

    graph.add_node(
        "gitArchaeology",
        agentNode(
            "Git Archaeology",
            "reading commit history and churn",
            runGitArchaeologyAgent,
        ),
    )

    graph.add_node(
        "dependency",
        agentNode(
            "Dependency",
            "auditing package dependencies",
            runDependencyAgent,
        ),
    )

    graph.add_node(
        "testCoverage",
        agentNode(
            "Test Coverage",
            "mapping tests to source files",
            runTestCoverageAgent,
        ),
    )

    graph.add_node(
        "businessLogic",
        agentNode(
            "Business Logic",
            "extracting domain rules",
            runBusinessLogicAgent,
        ),
    )

    graph.add_node(
        "debtDetection",
        agentNode(
            "Debt Detection",
            "scanning technical debt",
            runDebtDetectionAgent,
        ),
    )

    graph.add_node(
        "risk",
        agentNode(
            "Risk",
            "calculating risk heatmap",
            runRiskAgent,
        ),
    )

    graph.add_node(
        "onboardingReport",
        agentNode(
            "Onboarding Report",
            "generating final report",
            runOnboardingReportAgent,
        ),
    )

    graph.set_entry_point("ingestion")

    graph.add_edge("ingestion", "architecture")
    graph.add_edge("ingestion", "gitArchaeology")
    graph.add_edge("ingestion", "dependency")
    graph.add_edge("ingestion", "testCoverage")

    graph.add_edge(
        ["architecture", "gitArchaeology", "dependency", "testCoverage"],
        "businessLogic",
    )

    graph.add_edge("businessLogic", "debtDetection")
    graph.add_edge("debtDetection", "risk")
    graph.add_edge("risk", "onboardingReport")
    graph.add_edge("onboardingReport", END)

    return graph.compile()


def runAnalysis(state: ArchaeologistState) -> ArchaeologistState:
    """Run Codebase Archaeologist."""

    graph = buildDay11Graph()
    return graph.invoke(state)