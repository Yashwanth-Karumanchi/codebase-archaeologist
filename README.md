# Codebase Archaeologist

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent%20Orchestration-purple)
![Google GenAI](https://img.shields.io/badge/Google%20GenAI-Gemini%20LLM-blue?logo=google)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector%20Store-green)
![GitPython](https://img.shields.io/badge/GitPython-Repo%20Analysis-orange?logo=git)
![Tree-sitter](https://img.shields.io/badge/Tree--sitter-AST%20Parsing-lightgrey)
![Pydantic](https://img.shields.io/badge/Pydantic-Structured%20Schemas-red)
![Rich](https://img.shields.io/badge/Rich-Live%20CLI-teal)
![CLI](https://img.shields.io/badge/Interface-CLI-black)


Codebase Archaeologist is a backend-only CLI tool that analyzes a GitHub repository using specialized LangGraph agents and generates a structured codebase intelligence report.

You give it a GitHub URL. It clones the repository, runs multiple agents, builds a risk profile, and writes a report that helps a new engineer understand the codebase faster.

## What It Does

Codebase Archaeologist answers questions like:

```txt
What does this system do?
How is the code structured?
Which files should a new engineer read first?
Which modules are risky to change?
Where is the technical debt?
What dependencies are outdated or vulnerable?
Which important files are missing tests?
What business rules are hidden in the code?
```

## Output

For each analyzed repository, the tool creates:

```txt
output/{repoName}/
├── report.md
├── ingestion.json
├── architecture.json
├── git_summary.json
├── dependency_audit.json
├── test_coverage.json
├── business_logic.json
├── debt_registry.json
├── risk_heatmap.json
└── run_metadata.json
```

## Main Report

The main output is:

```txt
output/{repoName}/report.md
```

The report contains:

```txt
1. What Is This System
2. Architecture Overview
3. How To Get Oriented
4. Key Business Rules
5. What Not To Touch
6. Known Technical Debt
7. Dependency Health
8. Test Coverage Gaps
9. Open Questions
10. Recommended First Week Plan
```

## Agents

The project uses specialized agents. Each agent owns one responsibility.

```txt
Ingestion
Clones the repository, scans the file tree, detects languages, frameworks, entry points, config files, and test directories.

Architecture
Builds a dependency graph, calculates PageRank-style centrality, finds god files, detects circular dependencies, and summarizes the architecture.

Git Archaeology
Reads recent commits, calculates churn, identifies high-change files, summarizes key historical decisions, and finds danger zones.

Dependency
Reads dependency manifests, runs Python CVE audit where possible, identifies outdated packages, and summarizes dependency health.

Test Coverage
Finds test files, maps tests to source files, identifies untested critical modules, and evaluates test quality.

Business Logic
Reads central files and extracts domain concepts, business rules, workflows, and glossary terms.

Debt Detection
Finds TODOs, large functions, possible dead code, commented-out code, and cyclomatic complexity hotspots.

Risk
Combines churn, coupling, debt, and test coverage gaps into a file-level risk heatmap.

Onboarding Report
Synthesizes all previous agent outputs into the final Markdown intelligence report.

Q&A
Lets you ask questions about an already analyzed repository using the report, JSON outputs, and retrieved code chunks.
```

## CLI Logs

During execution, the CLI shows only agent activity and agent calls.

Example:

```txt
Agents
├── ✓ Ingestion: completed in 1.62s
│   └── gitTools.cloneRepo()
├── ✓ Architecture: completed in 1.85s
│   ├── astTools.buildDependencyGraph()
│   ├── astTools.calculatePageRankCentrality()
│   ├── llm.callStructuredLlm(architecture)
│   └── build ArchitectureResult
├── ✓ Git Archaeology: completed in 11.58s
│   ├── gitTools.readRecentCommits()
│   ├── calculate churn scores
│   ├── llm.callStructuredLlm(decisions)
│   └── llm.callStructuredLlm(danger)
└── ✓ Onboarding Report: completed in 4.94s
    ├── collect agent outputs
    └── save report.md
```

## Setup

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create the environment file:

```bash
copy .env.example .env
```

Add your Gemini API key:

```bash
GEMINI_API_KEY=your_key_here
```

## Requirements

Core dependencies:

```txt
google-genai
langgraph
langchain-core
gitpython
tree-sitter
tree-sitter-python
tree-sitter-javascript
chromadb
pydantic
radon
pip-audit
click
rich
python-dotenv
```

## Run Full Analysis

```bash
python main.py https://github.com/psf/requests
```

Run without starting Q&A:

```bash
python main.py https://github.com/psf/requests --skip-qa
```

Disable LLM cache:

```bash
python main.py https://github.com/psf/requests --no-cache
```

Use a custom output folder:

```bash
python main.py https://github.com/psf/requests --output ./myReports
```

## Run Q&A On Existing Output

After a repository has already been analyzed:

```bash
python main.py --qa-only ./output/requests
```

Example questions:

```txt
What does this repo do?
Where is authentication handled?
Which files should I read first?
What is the riskiest module?
What files are missing tests?
Which file is safest to refactor?
```

## Environment Variables

```bash
GEMINI_API_KEY=your_key_here
GITHUB_TOKEN=optional_for_private_repos
CACHE_ENABLED=true
OUTPUT_DIR=./output
TEMP_DIR=./tmp
LOG_LEVEL=INFO
```

## Cache

All LLM calls go through:

```txt
tools/llm.py
```

LLM responses are cached under:

```txt
cache/{repoHash}/
```

The cache key includes the prompt content hash. If the prompt changes, a new cache entry is created.

## Vector Store

Q&A uses ChromaDB to retrieve relevant code chunks.

Chroma data is stored under:

```txt
chroma/
```

This folder is generated locally and should not be committed.

## Validation

Run a smoke test against a known repository:

```bash
python validation/smokeTest.py --repo-url https://github.com/psf/requests --label requests
```

Run a final compile check:

```bash
python validation/finalCheck.py
```

## Project Structure

```txt
codebaseArchaeologist/
├── main.py
├── orchestrator.py
├── state.py
├── config.py
├── agents/
├── tools/
├── schemas/
├── prompts/
├── validation/
├── output/
├── cache/
├── chroma/
├── tmp/
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Security Notes

```txt
API keys are loaded from environment variables.
Agents do not receive raw API keys.
File reads go through fileTools.
Git operations go through gitTools.
LLM calls go through llm.py.
LLM structured outputs are parsed through Pydantic.
Repo cache paths use repo hashes, not raw repo URLs.
```

## Current Model

The default model is configured in:

```txt
config.py
```

Current value:

```txt
gemini-3.1-flash-lite
```

To change the model, update:

```txt
GEMINI_MODEL_NAME
```

## Final Output

The most important file is:

```txt
output/{repoName}/report.md
```

The supporting JSON files are useful for debugging, downstream tools, dashboards, and Q&A.
