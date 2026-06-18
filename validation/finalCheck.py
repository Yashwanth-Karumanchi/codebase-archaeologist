import compileall
from pathlib import Path


REQUIRED_FILES = (
    "main.py",
    "orchestrator.py",
    "state.py",
    "config.py",
    "requirements.txt",
    ".env.example",
    ".gitignore",
    "README.md",

    "agents/__init__.py",
    "agents/ingestion.py",
    "agents/architecture.py",
    "agents/gitArchaeology.py",
    "agents/dependency.py",
    "agents/testCoverage.py",
    "agents/businessLogic.py",
    "agents/debtDetection.py",
    "agents/risk.py",
    "agents/onboardingReport.py",
    "agents/qa.py",

    "tools/__init__.py",
    "tools/llm.py",
    "tools/gitTools.py",
    "tools/fileTools.py",
    "tools/astTools.py",
    "tools/vectorStore.py",
    "tools/promptTools.py",
    "tools/agentLogger.py",

    "schemas/__init__.py",
    "schemas/ingestion.py",
    "schemas/architecture.py",
    "schemas/gitArchaeology.py",
    "schemas/dependency.py",
    "schemas/testCoverage.py",
    "schemas/businessLogic.py",
    "schemas/debt.py",
    "schemas/risk.py",
    "schemas/report.py",
    "schemas/qa.py",

    "prompts/architecture.md",
    "prompts/gitArchaeology.md",
    "prompts/dependency.md",
    "prompts/testCoverage.md",
    "prompts/businessLogic.md",
    "prompts/debtDetection.md",
    "prompts/risk.md",
    "prompts/onboardingReport.md",
    "prompts/qa.md",

    "validation/smokeTest.py",
)


FORBIDDEN_TRACKED_PATHS = (
    ".env",
    ".venv",
    "venv",
    "env",
    "output",
    "cache",
    "chroma",
    "tmp",
    "__pycache__",
)


REQUIRED_GITIGNORE_ENTRIES = (
    ".env",
    ".venv/",
    "output/",
    "cache/",
    "chroma/",
    "tmp/",
    "__pycache__/",
)


def checkRequiredFiles() -> None:
    """Ensure required project files exist."""

    missingFiles = [
        filePath
        for filePath in REQUIRED_FILES
        if not Path(filePath).exists()
    ]

    if missingFiles:
        raise FileNotFoundError(f"Missing required files: {missingFiles}")


def checkGitignore() -> None:
    """Ensure sensitive and generated folders are ignored."""

    gitignorePath = Path(".gitignore")

    if not gitignorePath.exists():
        raise FileNotFoundError(".gitignore is missing.")

    gitignoreText = gitignorePath.read_text(encoding="utf-8")

    missingEntries = [
        entry
        for entry in REQUIRED_GITIGNORE_ENTRIES
        if entry not in gitignoreText
    ]

    if missingEntries:
        raise AssertionError(f"Missing .gitignore entries: {missingEntries}")


def checkForbiddenFilesNotPresent() -> None:
    """Warn if generated or sensitive paths exist in the project root."""

    presentPaths = [
        path
        for path in FORBIDDEN_TRACKED_PATHS
        if Path(path).exists()
    ]

    if presentPaths:
        print(f"Note: local ignored paths exist and should not be committed: {presentPaths}")


def compilePythonFiles() -> None:
    """Compile Python files to catch syntax errors."""

    success = compileall.compile_dir(
        ".",
        quiet=1,
        maxlevels=10,
    )

    if not success:
        raise SyntaxError("Python compilation failed.")


def checkOldGeminiSdkRemoved() -> None:
    """Ensure deprecated Gemini SDK usage is not used in project source."""

    forbiddenPatterns = (
        "google." + "generativeai",
        "Generative" + "Model",
        "genai." + "configure",
    )

    ignoredParts = {
        ".venv",
        "venv",
        "env",
        "__pycache__",
        ".git",
        "cache",
        "output",
        "chroma",
        "tmp",
    }

    pythonFiles = list(Path(".").rglob("*.py"))
    offenders: list[str] = []

    for filePath in pythonFiles:
        if any(part in ignoredParts for part in filePath.parts):
            continue

        text = filePath.read_text(encoding="utf-8", errors="ignore")

        if any(pattern in text for pattern in forbiddenPatterns):
            offenders.append(str(filePath))

    if offenders:
        raise AssertionError(f"Deprecated Gemini SDK usage found in: {offenders}")


def main() -> None:
    """Run final checks before pushing to GitHub."""

    checkRequiredFiles()
    checkGitignore()
    checkForbiddenFilesNotPresent()
    checkOldGeminiSdkRemoved()
    compilePythonFiles()

    print("Final check passed.")


if __name__ == "__main__":
    main()