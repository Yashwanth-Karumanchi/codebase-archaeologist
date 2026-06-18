import json
from pathlib import Path
from collections.abc import Iterable

from config import (
    CONFIG_FILE_NAMES,
    EXCLUDED_DIR_NAMES,
    LANGUAGE_BY_EXTENSION,
    TEST_DIR_NAMES,
)
from schemas import FileManifestItem


def shouldSkipPath(path: Path) -> bool:
    """Return true when a path belongs to generated or dependency folders."""

    return any(part in EXCLUDED_DIR_NAMES for part in path.parts)


def detectLanguage(extension: str) -> str:
    """Map a file extension to a language label."""

    return LANGUAGE_BY_EXTENSION.get(extension.lower(), "Other")


def resolveSandboxPath(repoPath: str, relativePath: str) -> Path:
    """Resolve a repo file path while blocking traversal outside the repo."""

    repoRoot = Path(repoPath).resolve()
    targetPath = (repoRoot / relativePath).resolve()

    if repoRoot not in targetPath.parents and targetPath != repoRoot:
        raise ValueError(f"Path escapes repository sandbox: {relativePath}")

    return targetPath


def readTextFile(
    repoPath: str,
    relativePath: str,
    maxChars: int | None = None,
) -> str:
    """Read a repository file through the sandbox path validator."""

    targetPath = resolveSandboxPath(repoPath, relativePath)

    if not targetPath.is_file():
        raise FileNotFoundError(relativePath)

    text = targetPath.read_text(encoding="utf-8", errors="ignore")

    if maxChars is None:
        return text

    return text[:maxChars]


def readProjectTextFile(projectPath: Path) -> str:
    """Read a project-owned file such as a Markdown prompt."""

    return projectPath.read_text(encoding="utf-8")


def countLines(text: str) -> int:
    """Count lines consistently for ingestion metrics."""

    if not text:
        return 0

    return text.count("\n") + 1


def iterReadableFiles(repoPath: str) -> Iterable[Path]:
    """Yield readable files after excluding generated folders."""

    repoRoot = Path(repoPath).resolve()

    for path in repoRoot.rglob("*"):
        relativePath = path.relative_to(repoRoot)

        if path.is_file() and not shouldSkipPath(relativePath):
            yield path


def buildFileManifest(repoPath: str) -> list[FileManifestItem]:
    """Create the file manifest used by downstream agents."""

    repoRoot = Path(repoPath).resolve()
    manifestItems: list[FileManifestItem] = []

    for path in iterReadableFiles(repoPath):
        relativePath = str(path.relative_to(repoRoot)).replace("\\", "/")
        text = path.read_text(encoding="utf-8", errors="ignore")
        extension = path.suffix.lower()

        manifestItems.append(
            FileManifestItem(
                path=relativePath,
                extension=extension,
                sizeBytes=path.stat().st_size,
                lineCount=countLines(text),
                language=detectLanguage(extension),
            )
        )

    return manifestItems


def findConfigFiles(filePaths: list[str]) -> list[str]:
    """Find config files listed in the project plan."""

    configFiles: list[str] = []

    for filePath in filePaths:
        path = Path(filePath)
        isWorkflow = ".github/workflows" in filePath
        isConfigName = path.name in CONFIG_FILE_NAMES

        if isWorkflow or isConfigName:
            configFiles.append(filePath)

    return sorted(configFiles)


def findTestDirs(filePaths: list[str]) -> list[str]:
    """Find test directories from discovered file paths."""

    testDirs = set()

    for filePath in filePaths:
        parts = Path(filePath).parts

        for index, part in enumerate(parts):
            if part in TEST_DIR_NAMES:
                testDirs.add("/".join(parts[: index + 1]) + "/")

    return sorted(testDirs)


def chunkTextByChars(text: str, charLimit: int) -> list[str]:
    """Split large text into fixed-size batches for LLM calls."""

    return [
        text[index : index + charLimit]
        for index in range(0, len(text), charLimit)
    ]


def writeJsonFile(path: Path, data: dict[str, object]) -> None:
    """Write JSON output consistently."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    
def writeTextFile(path: Path, text: str) -> None:
    """Write text output consistently."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def isSourceFile(relativePath: str) -> bool:
    """Return true when a file extension is treated as source code."""

    from config import SOURCE_EXTENSIONS

    return Path(relativePath).suffix.lower() in SOURCE_EXTENSIONS


def isTestFile(relativePath: str) -> bool:
    """Return true when a file path looks like a test file."""

    from config import TEST_FILE_PATTERNS

    path = Path(relativePath)
    pathLower = relativePath.lower()
    nameLower = path.name.lower()

    if any(part in {"tests", "test"} for part in path.parts):
        return True

    return any(pattern in nameLower or pattern in pathLower for pattern in TEST_FILE_PATTERNS)

def readTextPath(path: Path, maxChars: int | None = None) -> str:
    """Read a non-repo text file through one shared file utility."""

    text = path.read_text(encoding="utf-8", errors="ignore")

    if maxChars is None:
        return text

    return text[:maxChars]


def readJsonPath(path: Path) -> dict[str, object]:
    """Read a non-repo JSON file through one shared file utility."""

    return json.loads(path.read_text(encoding="utf-8"))