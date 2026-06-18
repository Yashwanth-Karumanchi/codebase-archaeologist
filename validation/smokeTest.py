import argparse
import json
from pathlib import Path
import subprocess
import sys


REQUIRED_OUTPUT_FILES = (
    "ingestion.json",
    "architecture.json",
    "git_summary.json",
    "dependency_audit.json",
    "test_coverage.json",
    "business_logic.json",
    "debt_registry.json",
    "risk_heatmap.json",
    "report.md",
    "run_metadata.json",
)

REQUIRED_REPORT_SECTIONS = (
    "## 1. What Is This System",
    "## 2. Architecture Overview",
    "## 3. How To Get Oriented",
    "## 4. Key Business Rules",
    "## 5. What Not To Touch",
    "## 6. Known Technical Debt",
    "## 7. Dependency Health",
    "## 8. Test Coverage Gaps",
    "## 9. Open Questions",
    "## 10. Recommended First Week Plan",
)


def _extractRepoName(repoUrl: str) -> str:
    """Extract repo name from a Git URL."""

    cleanUrl = repoUrl.rstrip("/")
    repoName = cleanUrl.split("/")[-1]

    if repoName.endswith(".git"):
        return repoName[:-4]

    return repoName


def _runAnalysis(repoUrl: str, outputDir: Path) -> None:
    """Run the CLI against one repository."""

    command = [
        sys.executable,
        "main.py",
        repoUrl,
        "--output",
        str(outputDir),
        "--skip-qa",
    ]

    result = subprocess.run(
        command,
        text=True,
        capture_output=True,
        check=False,
    )

    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr)
        raise RuntimeError("Analysis command failed.")


def _validateOutputFiles(repoOutputDir: Path) -> None:
    """Ensure all expected output artifacts exist."""

    missingFiles = [
        fileName
        for fileName in REQUIRED_OUTPUT_FILES
        if not (repoOutputDir / fileName).exists()
    ]

    if missingFiles:
        raise AssertionError(f"Missing output files: {missingFiles}")


def _validateJsonFiles(repoOutputDir: Path) -> None:
    """Ensure JSON outputs are parseable."""

    for filePath in repoOutputDir.glob("*.json"):
        json.loads(filePath.read_text(encoding="utf-8"))


def _validateReport(repoOutputDir: Path) -> None:
    """Ensure the report has the required sections."""

    report = (repoOutputDir / "report.md").read_text(encoding="utf-8")

    missingSections = [
        section
        for section in REQUIRED_REPORT_SECTIONS
        if section not in report
    ]

    if missingSections:
        raise AssertionError(f"Missing report sections: {missingSections}")


def _buildParser() -> argparse.ArgumentParser:
    """Create smoke-test argument parser."""

    parser = argparse.ArgumentParser(
        description="Run a Codebase Archaeologist smoke test."
    )
    parser.add_argument("--repo-url", required=True)
    parser.add_argument("--output", default="./validationOutput")
    parser.add_argument("--label", default="repo")

    return parser


def main() -> None:
    """Run analysis and validate generated outputs."""

    parser = _buildParser()
    args = parser.parse_args()

    outputDir = Path(args.output).resolve()
    repoName = _extractRepoName(args.repo_url)
    repoOutputDir = outputDir / repoName

    _runAnalysis(args.repo_url, outputDir)
    _validateOutputFiles(repoOutputDir)
    _validateJsonFiles(repoOutputDir)
    _validateReport(repoOutputDir)

    print(f"Smoke test passed for {args.label}: {repoName}")


if __name__ == "__main__":
    main()