import json

from config import (
    BUSINESS_LOGIC_BATCH_CHAR_LIMIT,
    CORE_FILES_LIMIT,
    PROMPTS_DIR,
)
from schemas import BusinessLogicResult, BusinessRuleExtraction
from state import ArchaeologistState
from tools.fileTools import chunkTextByChars, readProjectTextFile, readTextFile
from tools.llm import callStructuredLlm
from tools.promptTools import renderPrompt
from tools.agentLogger import logAgentCall


def _selectCoreFiles(state: ArchaeologistState) -> list[str]:
    """Select top central files from architecture output."""

    architecture = state["architecture"]
    ingestion = state["ingestion"]

    if architecture is None or ingestion is None:
        return []

    knownFiles = {item.path for item in ingestion.fileManifest}
    rankedFiles = sorted(
        architecture.centralityScores.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    selectedFiles = [
        filePath
        for filePath, _ in rankedFiles
        if filePath in knownFiles
    ]

    if selectedFiles:
        return selectedFiles[:CORE_FILES_LIMIT]

    return ingestion.entryPoints[:CORE_FILES_LIMIT]


def _readCoreFiles(state: ArchaeologistState, coreFiles: list[str]) -> str:
    """Read selected core files through fileTools."""

    ingestion = state["ingestion"]

    if ingestion is None:
        return ""

    sections: list[str] = []

    for filePath in coreFiles:
        codeText = readTextFile(
            repoPath=ingestion.repoPath,
            relativePath=filePath,
            maxChars=BUSINESS_LOGIC_BATCH_CHAR_LIMIT,
        )
        sections.append(f"\n--- FILE: {filePath} ---\n{codeText}")

    return "\n".join(sections)


def _buildPrompt(
    taskName: str,
    state: ArchaeologistState,
    coreFilesText: str,
    priorExtraction: str,
) -> str:
    """Build the Business Logic prompt."""

    architecture = state["architecture"]

    if architecture is None:
        architectureSummary = ""
    else:
        architectureSummary = architecture.architectureSummary

    promptTemplate = readProjectTextFile(PROMPTS_DIR / "businessLogic.md")

    return renderPrompt(
        promptTemplate,
        {
            "taskName": taskName,
            "architectureSummary": architectureSummary,
            "coreFiles": coreFilesText,
            "priorExtraction": priorExtraction,
        },
    )


def _mergeExtractions(
    extractions: list[BusinessRuleExtraction],
) -> BusinessRuleExtraction:
    """Merge batched business rule extractions."""

    rules: list[str] = []
    evidenceFiles: list[str] = []

    for extraction in extractions:
        rules.extend(extraction.businessRules)
        evidenceFiles.extend(extraction.evidenceFiles)

    return BusinessRuleExtraction(
        businessRules=sorted(set(rules)),
        evidenceFiles=sorted(set(evidenceFiles)),
    )


def runBusinessLogicAgent(state: ArchaeologistState) -> dict[str, object]:
    """Extract business rules and synthesize a domain model."""

    logAgentCall("Business Logic", "select top central files")
    coreFiles = _selectCoreFiles(state)
    
    logAgentCall("Business Logic", "read core files")
    coreFilesText = _readCoreFiles(state, coreFiles)
    batches = chunkTextByChars(
        coreFilesText,
        BUSINESS_LOGIC_BATCH_CHAR_LIMIT,
    )

    extractions: list[BusinessRuleExtraction] = []
    cacheHits: list[str] = []

    for batchIndex, batchText in enumerate(batches):
        prompt = _buildPrompt(
            taskName="extractBusinessRules",
            state=state,
            coreFilesText=batchText,
            priorExtraction="{}",
        )
        
        logAgentCall("Business Logic", f"llm.callStructuredLlm(businessLogicExtract{batchIndex})")
        extraction, cacheHit = callStructuredLlm(
            prompt=prompt,
            repoHash=state["repoHash"],
            agentName=f"businessLogicExtract{batchIndex}",
            schemaType=BusinessRuleExtraction,
            useCache=state["useCache"],
        )
        extractions.append(extraction)

        if cacheHit:
            cacheHits.append(f"businessLogicExtract{batchIndex}")

    mergedExtraction = _mergeExtractions(extractions)
    synthesisPrompt = _buildPrompt(
        taskName="synthesizeDomainModel",
        state=state,
        coreFilesText="",
        priorExtraction=json.dumps(mergedExtraction.model_dump(), indent=2),
    )

    logAgentCall("Business Logic", "llm.callStructuredLlm(businessLogicSynthesis)")
    businessLogic, synthesisCacheHit = callStructuredLlm(
        prompt=synthesisPrompt,
        repoHash=state["repoHash"],
        agentName="businessLogicSynthesis",
        schemaType=BusinessLogicResult,
        useCache=state["useCache"],
    )

    if synthesisCacheHit:
        cacheHits.append("businessLogicSynthesis")

    return {
        "businessLogic": businessLogic,
        "completedAgents": state["completedAgents"] + ["businessLogic"],
        "cacheHits": cacheHits,
    }