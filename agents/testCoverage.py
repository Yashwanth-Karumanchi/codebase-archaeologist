import json
from pathlib import Path
from tools.promptTools import renderPrompt

from config import PROMPTS_DIR, TOP_TEST_FILE_LIMIT
from schemas import TestCoverageLlmResult, TestCoverageResult
from state import ArchaeologistState
from tools.fileTools import (
    isSourceFile,
    isTestFile,
    readProjectTextFile,
    readTextFile,
)
from tools.llm import callStructuredLlm
from tools.agentLogger import logAgentCall

def _normalizeStem(filePath: str) -> str:
    """Create a comparable name stem for source-to-test mapping."""

    name = Path(filePath).stem.lower()

    for prefix in ("test_",):
        if name.startswith(prefix):
            name = name[len(prefix):]

    for suffix in ("_test", "_spec"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]

    return name.replace(".test", "").replace(".spec", "")


def _findSourceFiles(state: ArchaeologistState) -> list[str]:
    """Find source files from ingestion output."""

    ingestion = state["ingestion"]

    if ingestion is None:
        return []

    return sorted([
        item.path
        for item in ingestion.fileManifest
        if isSourceFile(item.path) and not isTestFile(item.path)
    ])


def _findTestFiles(state: ArchaeologistState) -> list[str]:
    """Find test files from ingestion output."""

    ingestion = state["ingestion"]

    if ingestion is None:
        return []

    return sorted([
        item.path
        for item in ingestion.fileManifest
        if isSourceFile(item.path) and isTestFile(item.path)
    ])


def _mapSourceToTests(
    sourceFiles: list[str],
    testFiles: list[str],
) -> dict[str, list[str]]:
    """Map source files to likely corresponding tests."""

    testByStem: dict[str, list[str]] = {}

    for testFile in testFiles:
        testByStem.setdefault(_normalizeStem(testFile), []).append(testFile)

    mapping: dict[str, list[str]] = {}

    for sourceFile in sourceFiles:
        sourceStem = _normalizeStem(sourceFile)
        matches = testByStem.get(sourceStem, [])

        if matches:
            mapping[sourceFile] = sorted(matches)

    return mapping


def _findUntestedCritical(
    state: ArchaeologistState,
    sourceFiles: list[str],
    filesWithTests: list[str],
) -> list[str]:
    """Find central files that appear to have no tests."""

    architecture = state["architecture"]

    if architecture is None:
        return []

    testedSet = set(filesWithTests)
    sourceSet = set(sourceFiles)
    rankedFiles = sorted(
        architecture.centralityScores.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    return [
        filePath
        for filePath, _ in rankedFiles
        if filePath in sourceSet and filePath not in testedSet
    ][:10]


def _readTestContents(
    state: ArchaeologistState,
    testFiles: list[str],
) -> str:
    """Read a bounded set of test files for quality analysis."""

    ingestion = state["ingestion"]

    if ingestion is None:
        return ""

    sections: list[str] = []

    for filePath in testFiles[:TOP_TEST_FILE_LIMIT]:
        text = readTextFile(ingestion.repoPath, filePath, maxChars=20_000)
        sections.append(f"\n--- TEST FILE: {filePath} ---\n{text}")

    return "\n".join(sections)


def runTestCoverageAgent(state: ArchaeologistState) -> dict[str, object]:
    """Map tests to source files and assess test quality."""

    logAgentCall("Test Coverage", "find source files")
    sourceFiles = _findSourceFiles(state)
    
    logAgentCall("Test Coverage", "find test files")
    testFiles = _findTestFiles(state)
    
    logAgentCall("Test Coverage", "map source files to tests")
    sourceToTests = _mapSourceToTests(sourceFiles, testFiles)
    filesWithTests = sorted(sourceToTests.keys())
    coverageRatio = round(len(filesWithTests) / len(sourceFiles), 4) if sourceFiles else 0.0
    untestedCritical = _findUntestedCritical(state, sourceFiles, filesWithTests)

    coverageFacts = {
        "totalSourceFiles": len(sourceFiles),
        "filesWithTests": filesWithTests,
        "coverageRatio": coverageRatio,
        "untestedCritical": untestedCritical,
        "sourceToTests": sourceToTests,
    }

    promptTemplate = readProjectTextFile(PROMPTS_DIR / "testCoverage.md")
    prompt = renderPrompt(
        promptTemplate,
        {
            "coverageFacts": json.dumps(coverageFacts, indent=2),
            "testContents": _readTestContents(state, testFiles),
        },
    )
    
    logAgentCall("Test Coverage", "llm.callStructuredLlm(testCoverage)")
    llmResult, cacheHit = callStructuredLlm(
        prompt=prompt,
        repoHash=state["repoHash"],
        agentName="testCoverage",
        schemaType=TestCoverageLlmResult,
        useCache=state["useCache"],
    )

    result = TestCoverageResult(
        totalSourceFiles=len(sourceFiles),
        filesWithTests=filesWithTests,
        coverageRatio=coverageRatio,
        untestedCritical=untestedCritical,
        testQuality=llmResult.testQuality,
        coverageSummary=llmResult.coverageSummary,
    )

    return {
        "testCoverage": result,
        "completedAgents": ["testCoverage"],
        "cacheHits": ["testCoverage"] if cacheHit else [],
    }