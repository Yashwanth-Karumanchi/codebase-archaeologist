from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from config import (
    CACHE_DIR,
    GEMINI_API_KEY,
    GEMINI_MODEL_NAME,
    LLM_MAX_OUTPUT_TOKENS,
    LLM_TEMPERATURE,
)

ModelT = TypeVar("ModelT", bound=BaseModel)


@dataclass(frozen=True)
class LlmResponse:
    """Raw LLM text plus cache status."""

    text: str
    cacheHit: bool


def _createClient() -> genai.Client:
    """Create the only Gemini client used by the project."""

    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is missing.")

    return genai.Client(api_key=GEMINI_API_KEY)


def _buildPromptHash(prompt: str) -> str:
    """Hash the full prompt so cache correctness follows content, not names."""

    return sha256(prompt.encode("utf-8")).hexdigest()[:16]


def _buildCachePath(repoHash: str, agentName: str, prompt: str) -> Path:
    """Keep cache under repo hash while making each response content-addressed."""

    promptHash = _buildPromptHash(prompt)
    return CACHE_DIR / repoHash / f"{agentName}-{promptHash}.json"


def callLlm(
    prompt: str,
    repoHash: str,
    agentName: str,
    useCache: bool = True,
) -> LlmResponse:
    """Single controlled LLM call with local caching."""

    cachePath = _buildCachePath(repoHash, agentName, prompt)

    if useCache and cachePath.exists():
        cachedData = json.loads(cachePath.read_text(encoding="utf-8"))
        return LlmResponse(text=cachedData["response"], cacheHit=True)

    client = _createClient()
    response = client.models.generate_content(
        model=GEMINI_MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=LLM_TEMPERATURE,
            max_output_tokens=LLM_MAX_OUTPUT_TOKENS,
        ),
    )

    resultText = response.text or ""

    cachePath.parent.mkdir(parents=True, exist_ok=True)
    cachePath.write_text(
        json.dumps({"response": resultText}, indent=2),
        encoding="utf-8",
    )

    return LlmResponse(text=resultText, cacheHit=False)


def _extractJsonObject(text: str) -> str:
    """Extract the first JSON object from an LLM response."""

    startIndex = text.find("{")
    endIndex = text.rfind("}")

    if startIndex == -1 or endIndex == -1 or endIndex <= startIndex:
        raise ValueError("LLM response did not contain a JSON object.")

    return text[startIndex : endIndex + 1]


def callStructuredLlm(
    prompt: str,
    repoHash: str,
    agentName: str,
    schemaType: type[ModelT],
    useCache: bool = True,
) -> tuple[ModelT, bool]:
    """Call the LLM and parse the response through a Pydantic schema."""

    response = callLlm(
        prompt=prompt,
        repoHash=repoHash,
        agentName=agentName,
        useCache=useCache,
    )
    jsonText = _extractJsonObject(response.text)
    parsedResult = schemaType.model_validate_json(jsonText)
    return parsedResult, response.cacheHit