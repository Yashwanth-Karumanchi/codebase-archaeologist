import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tools.promptTools import renderPrompt

from config import (
    ABANDONED_DEPENDENCY_DAYS,
    OUTDATED_MAJOR_VERSION_GAP,
    PROMPTS_DIR,
)
from schemas import CveFinding, DependencyFinding, DependencyLlmResult, DependencyResult
from state import ArchaeologistState
from tools.fileTools import readProjectTextFile, readTextFile, resolveSandboxPath
from tools.llm import callStructuredLlm
from tools.agentLogger import logAgentCall


def _parseRequirementLine(line: str) -> DependencyFinding | None:
    """Parse one requirements.txt line."""

    cleanLine = line.split("#", maxsplit=1)[0].strip()

    if not cleanLine or cleanLine.startswith("-"):
        return None

    match = re.match(r"([A-Za-z0-9_.-]+)\s*([=<>~!]+)?\s*([A-Za-z0-9_.+-]*)?", cleanLine)

    if not match:
        return None

    return DependencyFinding(
        name=match.group(1),
        currentVersion=match.group(3) or "unknown",
        ecosystem="pypi",
    )


def _parseRequirements(repoPath: str, filePath: str) -> list[DependencyFinding]:
    """Parse Python requirements."""

    text = readTextFile(repoPath, filePath)
    dependencies: list[DependencyFinding] = []

    for line in text.splitlines():
        finding = _parseRequirementLine(line)

        if finding is not None:
            dependencies.append(finding)

    return dependencies


def _parsePackageJson(repoPath: str, filePath: str) -> list[DependencyFinding]:
    """Parse npm dependencies from package.json."""

    data = json.loads(readTextFile(repoPath, filePath))
    dependencies: list[DependencyFinding] = []

    for section in ("dependencies", "devDependencies"):
        for name, version in data.get(section, {}).items():
            dependencies.append(
                DependencyFinding(
                    name=name,
                    currentVersion=str(version),
                    ecosystem="npm",
                )
            )

    return dependencies


def _parseSimpleManifest(
    repoPath: str,
    filePath: str,
    ecosystem: str,
) -> list[DependencyFinding]:
    """Parse non-Python manifest names without deep version logic."""

    text = readTextFile(repoPath, filePath)
    dependencies: list[DependencyFinding] = []

    for line in text.splitlines():
        cleanLine = line.strip()

        if not cleanLine or cleanLine.startswith(("#", "//")):
            continue

        if ecosystem == "go" and cleanLine.startswith(("require ", "\t")):
            parts = cleanLine.replace("require ", "").split()
        elif ecosystem == "cargo" and "=" in cleanLine:
            parts = [cleanLine.split("=", maxsplit=1)[0].strip()]
        elif ecosystem == "maven" and "<artifactId>" in cleanLine:
            name = cleanLine.replace("<artifactId>", "").replace("</artifactId>", "").strip()
            parts = [name]
        else:
            continue

        if parts:
            dependencies.append(
                DependencyFinding(
                    name=parts[0],
                    currentVersion=parts[1] if len(parts) > 1 else "unknown",
                    ecosystem=ecosystem,
                )
            )

    return dependencies


def _runCommand(command: list[str], cwd: str) -> str:
    """Run an external package-audit command in one controlled place."""

    result = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    return result.stdout


def _runPipAudit(repoPath: str) -> list[CveFinding]:
    """Run pip-audit for Python CVE detection."""

    requirementsPath = Path(repoPath) / "requirements.txt"

    if not requirementsPath.exists():
        return []

    output = _runCommand(
        [
            sys.executable,
            "-m",
            "pip_audit",
            "-r",
            str(requirementsPath),
            "-f",
            "json",
        ],
        cwd=repoPath,
    )

    if not output.strip():
        return []

    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        return []

    findings: list[CveFinding] = []

    for dependency in data.get("dependencies", []):
        package = dependency.get("name", "unknown")

        for vulnerability in dependency.get("vulns", []):
            findings.append(
                CveFinding(
                    package=package,
                    cve=vulnerability.get("id", "unknown"),
                    severity=vulnerability.get("fix_versions", ["unknown"])[0]
                    if vulnerability.get("fix_versions")
                    else "unknown",
                )
            )

    return findings


def _getLatestPypiVersion(name: str, repoPath: str) -> str | None:
    """Query pip index for latest PyPI version."""

    output = _runCommand(
        [sys.executable, "-m", "pip", "index", "versions", name],
        cwd=repoPath,
    )

    for line in output.splitlines():
        if "Available versions:" in line:
            return line.split("Available versions:", maxsplit=1)[1].split(",")[0].strip()

    return None


def _getLatestNpmVersion(name: str, repoPath: str) -> str | None:
    """Query npm for latest package version."""

    output = _runCommand(["npm", "view", name, "version"], cwd=repoPath)
    cleanOutput = output.strip()

    return cleanOutput or None


def _majorVersion(version: str) -> int | None:
    """Extract major version number when possible."""

    match = re.search(r"(\d+)", version)

    if not match:
        return None

    return int(match.group(1))


def _isMajorOutdated(currentVersion: str, latestVersion: str | None) -> bool:
    """Return true when dependency is more than allowed major versions behind."""

    if latestVersion is None:
        return False

    currentMajor = _majorVersion(currentVersion)
    latestMajor = _majorVersion(latestVersion)

    if currentMajor is None or latestMajor is None:
        return False

    return latestMajor - currentMajor >= OUTDATED_MAJOR_VERSION_GAP


def _collectDependencies(state: ArchaeologistState) -> list[DependencyFinding]:
    """Collect dependencies from known package files."""

    ingestion = state["ingestion"]

    if ingestion is None:
        raise ValueError("Dependency agent requires ingestion.")

    dependencies: list[DependencyFinding] = []

    for filePath in ingestion.configFiles:
        name = Path(filePath).name

        if name == "requirements.txt":
            dependencies.extend(_parseRequirements(ingestion.repoPath, filePath))
        elif name == "package.json":
            dependencies.extend(_parsePackageJson(ingestion.repoPath, filePath))
        elif name == "go.mod":
            dependencies.extend(_parseSimpleManifest(ingestion.repoPath, filePath, "go"))
        elif name == "Cargo.toml":
            dependencies.extend(_parseSimpleManifest(ingestion.repoPath, filePath, "cargo"))
        elif name == "pom.xml":
            dependencies.extend(_parseSimpleManifest(ingestion.repoPath, filePath, "maven"))

    return dependencies


def _enrichVersions(
    dependencies: list[DependencyFinding],
    repoPath: str,
) -> list[DependencyFinding]:
    """Add latest package versions from package registries."""

    enriched: list[DependencyFinding] = []

    for dependency in dependencies:
        latestVersion = None

        if dependency.ecosystem == "pypi":
            latestVersion = _getLatestPypiVersion(dependency.name, repoPath)
        elif dependency.ecosystem == "npm":
            latestVersion = _getLatestNpmVersion(dependency.name, repoPath)

        enriched.append(
            dependency.model_copy(
                update={"latestVersion": latestVersion}
            )
        )

    return enriched


def runDependencyAgent(state: ArchaeologistState) -> dict[str, object]:
    """Audit dependencies and summarize dependency health."""

    repoPath = state["repoPath"]
    
    logAgentCall("Dependency", "collect dependencies from manifests")
    dependencies = _enrichVersions(_collectDependencies(state), repoPath)
    
    logAgentCall("Dependency", "pip-audit CVE scan")
    cves = _runPipAudit(repoPath)

    outdated = [
        f"{item.name} {item.currentVersion} latest {item.latestVersion}"
        for item in dependencies
        if _isMajorOutdated(item.currentVersion, item.latestVersion)
    ]
    abandoned: list[str] = []

    promptTemplate = readProjectTextFile(PROMPTS_DIR / "dependency.md")
    prompt = renderPrompt(
        promptTemplate,
        {
            "dependencyFindings": json.dumps(
                {
                    "dependencies": [item.model_dump() for item in dependencies],
                    "outdated": outdated,
                    "abandoned": abandoned,
                    "cves": [item.model_dump() for item in cves],
                },
                indent=2,
            ),
        },
    )

    logAgentCall("Dependency", "llm.callStructuredLlm(dependency)")
    llmResult, cacheHit = callStructuredLlm(
        prompt=prompt,
        repoHash=state["repoHash"],
        agentName="dependency",
        schemaType=DependencyLlmResult,
        useCache=state["useCache"],
    )

    result = DependencyResult(
        totalDependencies=len(dependencies),
        outdated=outdated,
        abandoned=abandoned,
        cves=cves,
        healthScore=llmResult.healthScore,
        priorityUpdates=llmResult.priorityUpdates,
        summary=llmResult.summary,
    )

    return {
        "dependencies": result,
        "completedAgents": ["dependency"],
        "cacheHits": ["dependency"] if cacheHit else [],
    }