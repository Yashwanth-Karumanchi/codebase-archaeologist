from pathlib import Path
import os

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent
PROMPTS_DIR = PROJECT_ROOT / "prompts"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() == "true"

OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "./output")).resolve()
TEMP_DIR = Path(os.getenv("TEMP_DIR", "./tmp")).resolve()
CACHE_DIR = Path("cache").resolve()

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

GEMINI_MODEL_NAME = "gemini-3.1-flash-lite"
LLM_TEMPERATURE = 0.2
LLM_MAX_OUTPUT_TOKENS = 8192

MAX_COMMITS_TO_READ = 500
SIGNIFICANT_COMMITS_LIMIT = 20
CORE_FILES_LIMIT = 15

BUSINESS_LOGIC_BATCH_CHAR_LIMIT = 200_000

GOD_FILE_IN_DEGREE_THRESHOLD = 10

PAGE_RANK_DAMPING_FACTOR = 0.85
PAGE_RANK_ITERATIONS = 30

MAX_CIRCULAR_DEPENDENCIES = 20

EXCLUDED_DIR_NAMES = frozenset({
    ".git",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    "vendor",
    ".venv",
    "venv",
    ".mypy_cache",
    ".pytest_cache",
})

ENTRY_POINT_NAMES = frozenset({
    "main.py",
    "index.js",
    "app.py",
    "server.go",
    "manage.py",
})

CONFIG_FILE_NAMES = frozenset({
    ".env.example",
    "docker-compose.yml",
    "Makefile",
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "pom.xml",
    "go.mod",
    "Cargo.toml",
})

TEST_DIR_NAMES = frozenset({
    "tests",
    "test",
})

LANGUAGE_BY_EXTENSION = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".rb": "Ruby",
    ".php": "PHP",
    ".sh": "Shell",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".json": "JSON",
    ".toml": "TOML",
    ".md": "Markdown",
}

LARGE_FUNCTION_LINE_THRESHOLD = 150
LARGE_FILE_LINE_THRESHOLD = 500

TODO_MARKERS = frozenset({
    "TODO",
    "FIXME",
    "HACK",
    "XXX",
    "TEMP",
    "NOCOMMIT",
})

SOURCE_EXTENSIONS = frozenset({
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".go",
    ".rs",
    ".java",
    ".rb",
    ".php",
})

TEST_FILE_PATTERNS = frozenset({
    "test_",
    "_test",
    ".test.",
    ".spec.",
    "_spec",
})

ABANDONED_DEPENDENCY_DAYS = 730
OUTDATED_MAJOR_VERSION_GAP = 1

RISK_CHURN_WEIGHT = 0.3
RISK_COUPLING_WEIGHT = 0.3
RISK_DEBT_WEIGHT = 0.2
RISK_TEST_GAP_WEIGHT = 0.2

TOP_RISK_MODULE_LIMIT = 10
TOP_TEST_FILE_LIMIT = 20

CHROMA_DIR = Path("chroma").resolve()
VECTOR_COLLECTION_NAME = "codebase_archaeologist"
VECTOR_CHUNK_CHAR_LIMIT = 4000
VECTOR_CHUNK_OVERLAP = 400

QA_HISTORY_LIMIT = 8
QA_CONTEXT_RESULT_COUNT = 5
REPORT_CONTEXT_CHAR_LIMIT = 40_000

VALIDATION_OUTPUT_DIR = Path("./validationOutput").resolve()