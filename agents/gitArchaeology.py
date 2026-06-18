import json
from tools.promptTools import renderPrompt

from config import (
    MAX_COMMITS_TO_READ,
    PROMPTS_DIR,
    SIGNIFICANT_COMMITS_LIMIT,
)
from schemas import (
    CommitSummary,
    GitArchaeologyResult,
    GitDangerLlmResult,
    GitDecisionLlmResult,
    RevertRecord,
)
from state import ArchaeologistState
from tools.fileTools import readProjectTextFile
from tools.gitTools import (
    formatCommitDate,
    getCommitFiles,
    getCommitLineChangeCount,
    readRecentCommits,
)
from tools.llm import callStructuredLlm
from tools.agentLogger import logAgentCall


def _buildCommitSummaries(repoPath: str) -> list[CommitSummary]:
    """Read recent commits and normalize them for LLM prompts."""

    commits = readRecentCommits(repoPath, MAX_COMMITS_TO_READ)
    summaries: list[CommitSummary] = []

    for commit in commits:
        summaries.append(
            CommitSummary(
                commitHash=commit.hexsha[:12],
                date=formatCommitDate(commit),
                author=commit.author.name,
                message=commit.message.strip().splitlines()[0],
                filesChanged=getCommitFiles(commit),
                linesChanged=getCommitLineChangeCount(commit),
            )
        )

    return summaries


def _calculateChurnScores(
    commits: list[CommitSummary],
) -> dict[str, float]:
    """Calculate normalized churn score per file."""

    touchedCounts: dict[str, int] = {}

    for commit in commits:
        for filePath in commit.filesChanged:
            touchedCounts[filePath] = touchedCounts.get(filePath, 0) + 1

    if not touchedCounts:
        return {}

    maxTouches = max(touchedCounts.values())

    # Churn hotspot idea follows Adam Tornhill's Code Maat / software
    # archaeology work: frequently changed files deserve extra attention.
    return {
        filePath: round(count / maxTouches, 4)
        for filePath, count in sorted(touchedCounts.items())
    }


def _findRevertHistory(
    commits: list[CommitSummary],
) -> list[RevertRecord]:
    """Identify commits whose messages look like reverts."""

    revertRecords: list[RevertRecord] = []

    for commit in commits:
        messageLower = commit.message.lower()

        if "revert" in messageLower or "rollback" in messageLower:
            revertRecords.append(
                RevertRecord(
                    commitHash=commit.commitHash,
                    message=commit.message,
                )
            )

    return revertRecords


def _buildContributorMap(
    commits: list[CommitSummary],
) -> dict[str, list[str]]:
    """Map contributors to files they frequently touched."""

    authorFiles: dict[str, set[str]] = {}

    for commit in commits:
        authorFiles.setdefault(commit.author, set()).update(commit.filesChanged)

    return {
        author: sorted(files)
        for author, files in sorted(authorFiles.items())
    }


def _findSignificantCommits(
    commits: list[CommitSummary],
) -> list[CommitSummary]:
    """Pick large or important-looking commits for LLM context."""

    importantWords = ("rewrite", "migration", "security", "auth", "refactor")
    rankedCommits = sorted(
        commits,
        key=lambda commit: (
            any(word in commit.message.lower() for word in importantWords),
            commit.linesChanged,
        ),
        reverse=True,
    )

    return rankedCommits[:SIGNIFICANT_COMMITS_LIMIT]


def _buildPrompt(
    taskName: str,
    commits: list[CommitSummary],
    churnScores: dict[str, float],
    revertHistory: list[RevertRecord],
    contributorMap: dict[str, list[str]],
) -> str:
    """Build one Git Archaeology prompt for a specific task."""

    promptTemplate = readProjectTextFile(PROMPTS_DIR / "gitArchaeology.md")

    return renderPrompt(
        promptTemplate,
        {
            "taskName": taskName,
            "commitSummaries": json.dumps(
                [commit.model_dump() for commit in commits],
                indent=2,
            ),
            "churnScores": json.dumps(churnScores, indent=2),
            "revertHistory": json.dumps(
                [record.model_dump() for record in revertHistory],
                indent=2,
            ),
            "contributorMap": json.dumps(contributorMap, indent=2),
        },
    )


def runGitArchaeologyAgent(state: ArchaeologistState) -> dict[str, object]:
    """Analyze recent Git history, churn, decisions, and danger zones."""

    logAgentCall("Git Archaeology", "gitTools.readRecentCommits()")
    commits = _buildCommitSummaries(state["repoPath"])
    
    logAgentCall("Git Archaeology", "calculate churn scores")
    churnScores = _calculateChurnScores(commits)
    revertHistory = _findRevertHistory(commits)
    contributorMap = _buildContributorMap(commits)
    significantCommits = _findSignificantCommits(commits)

    decisionsPrompt = _buildPrompt(
        "summarizeKeyDecisions",
        significantCommits,
        churnScores,
        revertHistory,
        contributorMap,
    )
    
    logAgentCall("Git Archaeology", "llm.callStructuredLlm(decisions)")
    decisions, decisionCacheHit = callStructuredLlm(
        prompt=decisionsPrompt,
        repoHash=state["repoHash"],
        agentName="gitArchaeologyDecisions",
        schemaType=GitDecisionLlmResult,
        useCache=state["useCache"],
    )

    dangerPrompt = _buildPrompt(
        "identifyDangerZones",
        significantCommits,
        churnScores,
        revertHistory,
        contributorMap,
    )
    
    logAgentCall("Git Archaeology", "llm.callStructuredLlm(danger)")
    danger, dangerCacheHit = callStructuredLlm(
        prompt=dangerPrompt,
        repoHash=state["repoHash"],
        agentName="gitArchaeologyDanger",
        schemaType=GitDangerLlmResult,
        useCache=state["useCache"],
    )

    dateRange = "unknown"

    if commits:
        dateRange = f"{commits[-1].date} to {commits[0].date}"

    gitArchaeology = GitArchaeologyResult(
        totalCommits=len(commits),
        dateRange=dateRange,
        churnScores=churnScores,
        keyDecisions=decisions.keyDecisions,
        dangerZones=danger.dangerZones,
        revertHistory=revertHistory,
        contributorMap=contributorMap,
        significantCommits=significantCommits,
    )

    newCacheHits = []
    if decisionCacheHit:
        newCacheHits.append("gitArchaeologyDecisions")
    if dangerCacheHit:
        newCacheHits.append("gitArchaeologyDanger")

    return {
        "gitArchaeology": gitArchaeology,
        "completedAgents": ["gitArchaeology"],
        "cacheHits": newCacheHits,
    }