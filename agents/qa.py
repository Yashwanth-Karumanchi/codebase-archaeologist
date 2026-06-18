from pathlib import Path
from tools.promptTools import renderPrompt

from config import (
    PROMPTS_DIR,
    QA_CONTEXT_RESULT_COUNT,
    QA_HISTORY_LIMIT,
    REPORT_CONTEXT_CHAR_LIMIT,
)
from schemas.qa import QaMessage
from tools.fileTools import readJsonPath, readProjectTextFile, readTextPath
from tools.llm import callLlm
from tools.vectorStore import queryVectorStore
from tools.agentLogger import logAgentCall


AGENT_OUTPUT_FILES = (
    "architecture.json",
    "git_summary.json",
    "dependency_audit.json",
    "test_coverage.json",
    "business_logic.json",
    "debt_registry.json",
    "risk_heatmap.json",
)


class QaSession:
    """Interactive Q&A session over one analyzed repo output directory."""

    def __init__(
        self,
        repoOutputDir: Path,
        useCache: bool,
    ) -> None:
        self.repoOutputDir = repoOutputDir
        self.useCache = useCache
        self.history: list[QaMessage] = []
        self.metadata = readJsonPath(repoOutputDir / "run_metadata.json")
        self.repoHash = str(self.metadata["repoHash"])

    def ask(self, question: str) -> str:
        """Answer one user question using report, JSON outputs, and retrieval."""

        prompt = self._buildPrompt(question)
        response = callLlm(
            prompt=prompt,
            repoHash=self.repoHash,
            agentName="qa",
            useCache=self.useCache,
        )

        answer = response.text.strip()
        self._appendHistory("user", question)
        self._appendHistory("assistant", answer)

        return answer

    def _appendHistory(self, role: str, content: str) -> None:
        """Keep bounded conversation history."""

        self.history.append(QaMessage(role=role, content=content))
        self.history = self.history[-QA_HISTORY_LIMIT:]

    def _buildPrompt(self, question: str) -> str:
        """Build the Q&A prompt from saved analysis and retrieved code."""

        promptTemplate = readProjectTextFile(PROMPTS_DIR / "qa.md")

        return renderPrompt(
            promptTemplate,
            {
                "userQuestion": question,
                "conversationHistory": self._buildHistoryContext(),
                "reportContext": self._loadReportContext(),
                "structuredContext": self._loadStructuredContext(),
                "retrievedContext": self._buildRetrievedContext(question),
            },
        )

    def _loadReportContext(self) -> str:
        """Load the generated Markdown report."""

        reportPath = self.repoOutputDir / "report.md"

        if not reportPath.exists():
            return "Report is missing."

        return readTextPath(reportPath, maxChars=REPORT_CONTEXT_CHAR_LIMIT)

    def _loadStructuredContext(self) -> str:
        """Load saved agent outputs as compact text context."""

        sections: list[str] = []

        for fileName in AGENT_OUTPUT_FILES:
            filePath = self.repoOutputDir / fileName

            if not filePath.exists():
                continue

            sections.append(
                f"\n--- {fileName} ---\n"
                + readTextPath(filePath, maxChars=REPORT_CONTEXT_CHAR_LIMIT)
            )

        return "\n".join(sections)

    def _buildRetrievedContext(self, question: str) -> str:
        """Retrieve relevant code chunks and format them with citations."""

        matches = queryVectorStore(
            repoHash=self.repoHash,
            query=question,
            resultCount=QA_CONTEXT_RESULT_COUNT,
        )

        sections: list[str] = []

        for match in matches:
            citation = f"{match.file}:{match.startLine}-{match.endLine}"
            sections.append(
                f"\n--- CODE {citation} ---\n{match.chunk}"
            )

        return "\n".join(sections)

    def _buildHistoryContext(self) -> str:
        """Format recent Q&A history."""

        return "\n".join(
            f"{message.role}: {message.content}"
            for message in self.history
        )


def runQaLoop(
    repoOutputDir: Path,
    useCache: bool,
) -> None:
    """Run an interactive terminal Q&A loop."""

    session = QaSession(
        repoOutputDir=repoOutputDir,
        useCache=useCache,
    )

    print("Q&A mode started. Type 'exit' to quit.")
    print("══════════════════════════════════════════")

    while True:
        question = input("> ").strip()

        if question.lower() in {"exit", "quit", "q"}:
            break

        if not question:
            continue

        answer = session.ask(question)
        print()
        print(answer)
        print()