import ast
import json
from pathlib import Path
from tools.promptTools import renderPrompt

from radon.complexity import cc_visit

from config import (
    LARGE_FILE_LINE_THRESHOLD,
    LARGE_FUNCTION_LINE_THRESHOLD,
    PROMPTS_DIR,
    TODO_MARKERS,
)
from schemas import (
    ComplexityHotspot,
    DebtResult,
    LargeFunctionFinding,
    TodoFinding,
)
from state import ArchaeologistState
from tools.fileTools import isSourceFile, readProjectTextFile, readTextFile
from tools.llm import callStructuredLlm
from tools.agentLogger import logAgentCall


def _scanTodos(repoPath: str, filePath: str) -> list[TodoFinding]:
    """Find TODO-like debt markers in one file."""

    text = readTextFile(repoPath, filePath)
    findings: list[TodoFinding] = []

    for index, line in enumerate(text.splitlines(), start=1):
        upperLine = line.upper()

        if any(marker in upperLine for marker in TODO_MARKERS):
            findings.append(
                TodoFinding(
                    file=filePath,
                    line=index,
                    text=line.strip(),
                )
            )

    return findings


def _scanPythonFunctions(
    repoPath: str,
    filePath: str,
) -> list[LargeFunctionFinding]:
    """Find Python functions that exceed the line threshold."""

    text = readTextFile(repoPath, filePath)
    tree = ast.parse(text)
    findings: list[LargeFunctionFinding] = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue

        if node.end_lineno is None:
            continue

        lineCount = node.end_lineno - node.lineno + 1

        if lineCount > LARGE_FUNCTION_LINE_THRESHOLD:
            findings.append(
                LargeFunctionFinding(
                    file=filePath,
                    function=node.name,
                    lines=lineCount,
                )
            )

    return findings


def _scanCommentedCode(repoPath: str, filePath: str) -> list[str]:
    """Find lines that look like commented-out code."""

    text = readTextFile(repoPath, filePath)
    findings: list[str] = []

    suspiciousTokens = ("def ", "class ", "return ", "if ", "for ", "while ", "function ")

    for index, line in enumerate(text.splitlines(), start=1):
        strippedLine = line.strip()

        if not strippedLine.startswith(("#", "//")):
            continue

        cleanLine = strippedLine.lstrip("#/ ").strip()

        if cleanLine.startswith(suspiciousTokens):
            findings.append(f"{filePath}:{index}")

    return findings


def _scanComplexity(repoPath: str, filePath: str) -> list[ComplexityHotspot]:
    """Calculate McCabe cyclomatic complexity for Python files."""

    if not filePath.endswith(".py"):
        return []

    text = readTextFile(repoPath, filePath)
    hotspots: list[ComplexityHotspot] = []

    # McCabe cyclomatic complexity: McCabe, 1976. radon implements the
    # standard branch-count metric used for maintainability screening.
    for block in cc_visit(text):
        if block.complexity >= 10:
            hotspots.append(
                ComplexityHotspot(
                    file=filePath,
                    function=block.name,
                    complexity=block.complexity,
                    line=block.lineno,
                )
            )

    return hotspots


def _findLargeFiles(filePathsWithLines: dict[str, int]) -> list[str]:
    """Find files that exceed the configured line threshold."""

    return sorted([
        filePath
        for filePath, lineCount in filePathsWithLines.items()
        if lineCount > LARGE_FILE_LINE_THRESHOLD
    ])


def _findPossibleDeadCode(repoPath: str, pythonFiles: list[str]) -> list[str]:
    """Find Python definitions that are never referenced by text search."""

    definitions: dict[str, str] = {}
    fullText = ""

    for filePath in pythonFiles:
        text = readTextFile(repoPath, filePath)
        fullText += "\n" + text

        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                definitions[node.name] = f"{filePath}:{node.lineno}"

    deadCode = []

    for name, location in definitions.items():
        if fullText.count(name) <= 1 and not name.startswith("_"):
            deadCode.append(location)

    return sorted(deadCode)


def _buildStaticFindings(state: ArchaeologistState) -> dict[str, object]:
    """Build all static debt findings before LLM severity rating."""

    ingestion = state["ingestion"]

    if ingestion is None:
        raise ValueError("Debt detection requires ingestion.")

    todos: list[TodoFinding] = []
    largeFunctions: list[LargeFunctionFinding] = []
    commentedOutCode: list[str] = []
    complexityHotspots: list[ComplexityHotspot] = []

    sourceFiles = [
        item.path
        for item in ingestion.fileManifest
        if isSourceFile(item.path)
    ]
    pythonFiles = [filePath for filePath in sourceFiles if filePath.endswith(".py")]
    lineMap = {
        item.path: item.lineCount
        for item in ingestion.fileManifest
    }

    for filePath in sourceFiles:
        try:
            todos.extend(_scanTodos(ingestion.repoPath, filePath))
            commentedOutCode.extend(_scanCommentedCode(ingestion.repoPath, filePath))
        except UnicodeDecodeError:
            continue

    for filePath in pythonFiles:
        try:
            largeFunctions.extend(_scanPythonFunctions(ingestion.repoPath, filePath))
            complexityHotspots.extend(_scanComplexity(ingestion.repoPath, filePath))
        except SyntaxError:
            continue

    return {
        "todos": [item.model_dump() for item in todos],
        "largeFunctions": [item.model_dump() for item in largeFunctions],
        "largeFiles": _findLargeFiles(lineMap),
        "deadCode": _findPossibleDeadCode(ingestion.repoPath, pythonFiles),
        "commentedOutCode": commentedOutCode,
        "complexityHotspots": [item.model_dump() for item in complexityHotspots],
    }


def runDebtDetectionAgent(state: ArchaeologistState) -> dict[str, object]:
    """Detect technical debt and ask the LLM to rate severity."""

    logAgentCall("Debt Detection", "select top static findings")
    staticFindings = _buildStaticFindings(state)
    promptTemplate = readProjectTextFile(PROMPTS_DIR / "debtDetection.md")
    prompt = renderPrompt(
        promptTemplate,
        {
            "staticFindings": json.dumps(staticFindings, indent=2),
        },
    )

    logAgentCall("Debt Detection", "llm.callStructuredLlm(debtDetection)")
    debt, cacheHit = callStructuredLlm(
        prompt=prompt,
        repoHash=state["repoHash"],
        agentName="debtDetection",
        schemaType=DebtResult,
        useCache=state["useCache"],
    )

    return {
        "debt": debt,
        "completedAgents": ["debtDetection"],
        "cacheHits": ["debtDetection"] if cacheHit else [],
    }