from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlparse, urlunparse
import shutil
from git import Repo

from config import GITHUB_TOKEN


@dataclass(frozen=True)
class CloneResult:
    """Local clone metadata."""

    repoPath: str
    repoName: str
    repoHash: str


def _stripCredentials(repoUrl: str) -> str:
    """Remove credentials before hashing or displaying repo URLs."""

    parsedUrl = urlparse(repoUrl)

    if "@" not in parsedUrl.netloc:
        return repoUrl

    cleanHost = parsedUrl.netloc.split("@", maxsplit=1)[1]
    cleanUrl = parsedUrl._replace(netloc=cleanHost)
    return urlunparse(cleanUrl)


def createRepoHash(repoUrl: str) -> str:
    """Create a stable hash without exposing tokens."""

    cleanUrl = _stripCredentials(repoUrl)
    return sha256(cleanUrl.encode("utf-8")).hexdigest()[:16]


def extractRepoName(repoUrl: str) -> str:
    """Derive a readable repo name from a Git URL."""

    cleanUrl = repoUrl.rstrip("/")
    name = cleanUrl.split("/")[-1]

    if name.endswith(".git"):
        return name[:-4]

    return name


def cloneRepo(repoUrl: str, tempDir: Path) -> CloneResult:
    """Clone a repo into a UUID sandbox directory."""

    repoName = extractRepoName(repoUrl)
    repoHash = createRepoHash(repoUrl)
    cloneRoot = tempDir / f"{repoName}-{uuid4().hex}"
    cloneRoot.parent.mkdir(parents=True, exist_ok=True)

    env = {}

    if GITHUB_TOKEN:
        env["GITHUB_TOKEN"] = GITHUB_TOKEN

    Repo.clone_from(repoUrl, cloneRoot, env=env)

    return CloneResult(
        repoPath=str(cloneRoot.resolve()),
        repoName=repoName,
        repoHash=repoHash,
    )


def openRepo(repoPath: str) -> Repo:
    """Open a local Git repository."""

    return Repo(repoPath)


def readRecentCommits(repoPath: str, maxCount: int) -> list[object]:
    """Read recent commits through GitPython."""

    repo = openRepo(repoPath)
    return list(repo.iter_commits(max_count=maxCount))


def getCommitFiles(commit: object) -> list[str]:
    """Return files touched by one commit."""

    return sorted(commit.stats.files.keys())


def getCommitLineChangeCount(commit: object) -> int:
    """Return insertions plus deletions for one commit."""

    return commit.stats.total["insertions"] + commit.stats.total["deletions"]


def formatCommitDate(commit: object) -> str:
    """Format commit datetime as ISO date."""

    return datetime.fromtimestamp(commit.committed_date).date().isoformat()

def cleanupTempDir(tempDir: Path) -> None:
    """Delete cloned temporary repositories after analysis finishes."""

    tempRoot = tempDir.resolve()

    if not tempRoot.exists():
        return

    for childPath in tempRoot.iterdir():
        resolvedChild = childPath.resolve()

        if tempRoot not in resolvedChild.parents:
            continue

        if resolvedChild.is_dir():
            shutil.rmtree(resolvedChild, ignore_errors=True)
        else:
            resolvedChild.unlink(missing_ok=True)