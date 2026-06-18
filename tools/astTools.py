import re
from pathlib import Path

from config import (
    GOD_FILE_IN_DEGREE_THRESHOLD,
    MAX_CIRCULAR_DEPENDENCIES,
    PAGE_RANK_DAMPING_FACTOR,
    PAGE_RANK_ITERATIONS,
)
from schemas import FileManifestItem
from tools.fileTools import readTextFile


def _extractQuotedModule(text: str) -> str | None:
    """Extract a quoted import target from JavaScript or TypeScript."""

    match = re.search(r"['\"]([^'\"]+)['\"]", text)

    if not match:
        return None

    return match.group(1)


def _extractPythonImportsWithTreeSitter(codeText: str) -> list[str]:
    """Extract Python imports using tree-sitter nodes."""

    from tree_sitter import Language, Parser
    import tree_sitter_python

    parser = Parser()
    parser.language = Language(tree_sitter_python.language())
    tree = parser.parse(codeText.encode("utf-8"))

    imports: list[str] = []

    def visitNode(node: object) -> None:
        if node.type in {"import_statement", "import_from_statement"}:
            nodeText = codeText[node.start_byte : node.end_byte]
            imports.extend(_parsePythonImportText(nodeText))

        for child in node.children:
            visitNode(child)

    visitNode(tree.root_node)
    return imports


def _parsePythonImportText(importText: str) -> list[str]:
    """Turn a Python import statement into module names."""

    cleanText = importText.strip()

    if cleanText.startswith("from "):
        modulePart = cleanText.split(" import ", maxsplit=1)[0]
        return [modulePart.replace("from ", "").strip()]

    if cleanText.startswith("import "):
        names = cleanText.replace("import ", "").split(",")
        return [name.strip().split(" as ")[0] for name in names]

    return []


def _extractJsImportsWithTreeSitter(codeText: str) -> list[str]:
    """Extract JS/TS imports using tree-sitter import nodes."""

    from tree_sitter import Language, Parser
    import tree_sitter_javascript

    parser = Parser()
    parser.language = Language(tree_sitter_javascript.language())
    tree = parser.parse(codeText.encode("utf-8"))

    imports: list[str] = []

    def visitNode(node: object) -> None:
        if node.type == "import_statement":
            nodeText = codeText[node.start_byte : node.end_byte]
            moduleName = _extractQuotedModule(nodeText)

            if moduleName:
                imports.append(moduleName)

        for child in node.children:
            visitNode(child)

    visitNode(tree.root_node)
    return imports


def extractImports(repoPath: str, relativePath: str) -> list[str]:
    """Extract imports from supported source files."""

    codeText = readTextFile(repoPath, relativePath)
    extension = Path(relativePath).suffix.lower()

    if extension == ".py":
        return _extractPythonImportsWithTreeSitter(codeText)

    if extension in {".js", ".jsx", ".ts", ".tsx"}:
        return _extractJsImportsWithTreeSitter(codeText)

    return []


def _buildPythonModuleIndex(
    fileManifest: list[FileManifestItem],
) -> dict[str, str]:
    """Map Python module names to repo file paths."""

    moduleIndex: dict[str, str] = {}

    for item in fileManifest:
        if item.extension != ".py":
            continue

        path = Path(item.path)
        moduleName = ".".join(path.with_suffix("").parts)
        moduleIndex[moduleName] = item.path

        if path.name == "__init__.py":
            packageName = ".".join(path.parent.parts)
            moduleIndex[packageName] = item.path

    return moduleIndex


def _resolvePythonImport(
    importName: str,
    moduleIndex: dict[str, str],
) -> str | None:
    """Resolve an import name to an internal Python file."""

    cleanName = importName.lstrip(".")

    if cleanName in moduleIndex:
        return moduleIndex[cleanName]

    parentParts = cleanName.split(".")

    while parentParts:
        candidate = ".".join(parentParts)

        if candidate in moduleIndex:
            return moduleIndex[candidate]

        parentParts.pop()

    return None


def _resolveJsImport(
    currentFile: str,
    importName: str,
    filePaths: set[str],
) -> str | None:
    """Resolve a relative JS/TS import to an internal source file."""

    if not importName.startswith("."):
        return None

    currentDir = Path(currentFile).parent
    basePath = (currentDir / importName).as_posix()
    candidates = [
        basePath,
        f"{basePath}.js",
        f"{basePath}.jsx",
        f"{basePath}.ts",
        f"{basePath}.tsx",
        f"{basePath}/index.js",
        f"{basePath}/index.ts",
    ]

    for candidate in candidates:
        if candidate in filePaths:
            return candidate

    return None


def buildDependencyGraph(
    repoPath: str,
    fileManifest: list[FileManifestItem],
) -> dict[str, list[str]]:
    """Build file-to-file dependency graph from imports."""

    graph: dict[str, list[str]] = {}
    filePaths = {item.path for item in fileManifest}
    pythonModuleIndex = _buildPythonModuleIndex(fileManifest)

    for item in fileManifest:
        if item.extension not in {".py", ".js", ".jsx", ".ts", ".tsx"}:
            continue

        resolvedImports: list[str] = []

        for importName in extractImports(repoPath, item.path):
            resolvedPath = _resolvePythonImport(importName, pythonModuleIndex)

            if resolvedPath is None:
                resolvedPath = _resolveJsImport(item.path, importName, filePaths)

            if resolvedPath and resolvedPath != item.path:
                resolvedImports.append(resolvedPath)

        graph[item.path] = sorted(set(resolvedImports))

    return graph


def calculatePageRankCentrality(
    graph: dict[str, list[str]],
) -> dict[str, float]:
    """Calculate PageRank-style centrality for dependency importance."""

    nodes = set(graph.keys())

    for targets in graph.values():
        nodes.update(targets)

    if not nodes:
        return {}

    nodeCount = len(nodes)
    scores = {node: 1.0 / nodeCount for node in nodes}

    # PageRank formula: Brin and Page, 1998. Used here because dependency
    # importance flows through incoming references, not raw file size.
    for _ in range(PAGE_RANK_ITERATIONS):
        nextScores = {
            node: (1 - PAGE_RANK_DAMPING_FACTOR) / nodeCount
            for node in nodes
        }

        for source, targets in graph.items():
            if not targets:
                continue

            share = scores[source] / len(targets)

            for target in targets:
                nextScores[target] += PAGE_RANK_DAMPING_FACTOR * share

        scores = nextScores

    maxScore = max(scores.values())

    return {
        node: round(score / maxScore, 4)
        for node, score in scores.items()
    }


def findGodFiles(graph: dict[str, list[str]]) -> list[str]:
    """Find files with high incoming dependency count."""

    inDegree: dict[str, int] = {}

    for targets in graph.values():
        for target in targets:
            inDegree[target] = inDegree.get(target, 0) + 1

    return sorted([
        filePath
        for filePath, degree in inDegree.items()
        if degree > GOD_FILE_IN_DEGREE_THRESHOLD
    ])


def findCircularDependencies(
    graph: dict[str, list[str]],
) -> list[str]:
    """Find simple dependency cycles for architecture reporting."""

    cycles: list[str] = []
    visiting: list[str] = []

    def visitNode(node: str) -> None:
        if len(cycles) >= MAX_CIRCULAR_DEPENDENCIES:
            return

        if node in visiting:
            cycle = visiting[visiting.index(node):] + [node]
            cycles.append(" -> ".join(cycle))
            return

        visiting.append(node)

        for target in graph.get(node, []):
            visitNode(target)

        visiting.pop()

    for node in graph:
        visitNode(node)

    return sorted(set(cycles))