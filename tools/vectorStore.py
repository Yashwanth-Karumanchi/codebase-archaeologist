from dataclasses import dataclass
from hashlib import sha256

import chromadb

from config import (
    CHROMA_DIR,
    VECTOR_CHUNK_CHAR_LIMIT,
    VECTOR_CHUNK_OVERLAP,
    VECTOR_COLLECTION_NAME,
)
from schemas import FileManifestItem
from tools.fileTools import isSourceFile, readTextFile


@dataclass(frozen=True)
class VectorSearchResult:
    """One retrieved code chunk with citation metadata."""

    file: str
    chunk: str
    startLine: int
    endLine: int
    distance: float | None


def _getClient() -> chromadb.PersistentClient:
    """Create a persistent ChromaDB client."""

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_DIR))


def _getCollectionName(repoHash: str) -> str:
    """Create a stable repo-specific collection name."""

    return f"{VECTOR_COLLECTION_NAME}_{repoHash}"


def _getCollection(repoHash: str) -> object:
    """Get or create a repo-specific Chroma collection."""

    client = _getClient()
    return client.get_or_create_collection(name=_getCollectionName(repoHash))


def resetVectorStore(repoHash: str) -> None:
    """Delete an existing repo collection before rebuilding it."""

    client = _getClient()
    collectionName = _getCollectionName(repoHash)

    try:
        client.delete_collection(collectionName)
    except Exception as error:
        errorText = str(error).lower()

        if "does not exist" in errorText or "not found" in errorText:
            return

        raise


def _chunkTextWithLines(text: str) -> list[tuple[str, int, int]]:
    """Split source code into overlapping chunks with line ranges."""

    lines = text.splitlines()
    chunks: list[tuple[str, int, int]] = []
    startIndex = 0

    while startIndex < len(lines):
        currentLines: list[str] = []
        currentChars = 0
        endIndex = startIndex

        while endIndex < len(lines):
            nextLine = lines[endIndex]
            nextLength = len(nextLine) + 1

            if currentLines and currentChars + nextLength > VECTOR_CHUNK_CHAR_LIMIT:
                break

            currentLines.append(nextLine)
            currentChars += nextLength
            endIndex += 1

        if endIndex == startIndex:
            currentLines = [lines[startIndex]]
            endIndex = startIndex + 1

        chunkText = "\n".join(currentLines)

        if chunkText.strip():
            chunks.append((chunkText, startIndex + 1, endIndex))

        if endIndex >= len(lines):
            break

        overlapChars = 0
        nextStart = endIndex

        while nextStart > startIndex and overlapChars < VECTOR_CHUNK_OVERLAP:
            nextStart -= 1
            overlapChars += len(lines[nextStart]) + 1

        if nextStart <= startIndex:
            nextStart = endIndex

        startIndex = nextStart

    return chunks


def _buildChunkId(
    repoHash: str,
    filePath: str,
    startLine: int,
    endLine: int,
) -> str:
    """Create deterministic chunk IDs so repeated indexing is stable."""

    rawId = f"{repoHash}:{filePath}:{startLine}:{endLine}"
    return sha256(rawId.encode("utf-8")).hexdigest()


def buildVectorStore(
    repoPath: str,
    repoHash: str,
    fileManifest: list[FileManifestItem],
) -> int:
    """Index source files into ChromaDB for later Q&A retrieval."""

    collection = _getCollection(repoHash)
    documentIds: list[str] = []
    documents: list[str] = []
    metadatas: list[dict[str, str | int]] = []

    for item in fileManifest:
        if not isSourceFile(item.path):
            continue

        text = readTextFile(repoPath, item.path)
        chunks = _chunkTextWithLines(text)

        for chunkText, startLine, endLine in chunks:
            documentIds.append(
                _buildChunkId(repoHash, item.path, startLine, endLine)
            )
            documents.append(chunkText)
            metadatas.append(
                {
                    "file": item.path,
                    "startLine": startLine,
                    "endLine": endLine,
                }
            )

    if documents:
        collection.add(
            ids=documentIds,
            documents=documents,
            metadatas=metadatas,
        )

    return len(documents)


def queryVectorStore(
    repoHash: str,
    query: str,
    resultCount: int = 5,
) -> list[VectorSearchResult]:
    """Query indexed code chunks from ChromaDB."""

    collection = _getCollection(repoHash)
    result = collection.query(
        query_texts=[query],
        n_results=resultCount,
    )

    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]

    matches: list[VectorSearchResult] = []

    for index, document in enumerate(documents):
        metadata = metadatas[index] if index < len(metadatas) else {}
        distance = distances[index] if index < len(distances) else None

        matches.append(
            VectorSearchResult(
                file=str(metadata.get("file", "unknown")),
                chunk=document,
                startLine=int(metadata.get("startLine", 0)),
                endLine=int(metadata.get("endLine", 0)),
                distance=distance,
            )
        )

    return matches