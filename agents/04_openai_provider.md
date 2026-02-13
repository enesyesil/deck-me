# 04 — OpenAI Research Provider

> Full implementation guide for the OpenAI research provider.  
> This is the primary (and initially only active) provider.

---

## 1) File Location

`apps/backend/app/providers/openai_provider.py`

---

## 2) Full Implementation

```python
"""OpenAI research provider — primary implementation."""

import json
import time
from typing import AsyncIterator
import structlog
import httpx
from openai import AsyncOpenAI, RateLimitError as OpenAIRateLimitError, AuthenticationError as OpenAIAuthError

from app.providers.base import (
    ResearchProvider, ResearchChunk, ProviderError,
    RateLimitError, AuthenticationError,
)
from app.models.research import ResearchRunRequest

logger = structlog.get_logger()


# ─── Model Configuration ──────────────────────────────────

MODELS = {
    "gpt-4o": {
        "id": "gpt-4o",
        "name": "GPT-4o",
        "context_window": 128_000,
        "max_output_tokens": 16_384,
        "cost_per_1k_input": 0.0025,
        "cost_per_1k_output": 0.01,
    },
    "gpt-4o-mini": {
        "id": "gpt-4o-mini",
        "name": "GPT-4o Mini",
        "context_window": 128_000,
        "max_output_tokens": 16_384,
        "cost_per_1k_input": 0.00015,
        "cost_per_1k_output": 0.0006,
    },
}

# ─── Depth → Model + Token Mapping ────────────────────────

DEPTH_CONFIG = {
    "quick": {
        "model": "gpt-4o-mini",
        "max_output_tokens": 3_000,
        "temperature": 0.3,
        "description": "Fast overview, fewer sections",
    },
    "standard": {
        "model": "gpt-4o",
        "max_output_tokens": 6_000,
        "temperature": 0.4,
        "description": "Balanced depth with citations",
    },
    "deep": {
        "model": "gpt-4o",
        "max_output_tokens": 12_000,
        "temperature": 0.5,
        "description": "Exhaustive research with detailed sourcing",
    },
}


# ─── System Prompt ─────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert research analyst creating content for academic-quality presentation slides.

Your task: research the given topic and produce a structured JSON report.

OUTPUT FORMAT (strict JSON, no markdown wrapping):
{
  "title": "Research title",
  "summary": "2-3 sentence overview of the topic (max 500 chars)",
  "sections": [
    {
      "heading": "Section Title",
      "summaryBullets": ["bullet 1 (max 160 chars)", "bullet 2", ...],
      "keyDates": ["1969: Moon landing", ...],
      "claims": [
        {
          "text": "Factual claim statement",
          "citationIds": [0, 1],
          "confidence": "high"
        }
      ],
      "visualSuggestions": [
        {
          "type": "image",
          "query": "search query for wikimedia commons",
          "preferredSource": "wikimedia",
          "whyThisVisual": "Shows the key concept visually (max 120 chars)",
          "placementHint": "hero"
        }
      ]
    }
  ],
  "citations": [
    {
      "url": "https://...",
      "title": "Source Title",
      "publisher": "Publisher Name",
      "author": "Author Name (if known)",
      "snippet": "Brief quote or summary (max 240 chars)"
    }
  ]
}

RULES:
- Be factual and objective. Distinguish verified facts from interpretations.
- Each section must have 3-8 summary bullets, each under 160 characters.
- If visual queries are requested, each section MUST have >= 1 visual suggestion.
- Citations should reference real, verifiable sources when possible.
- Claims must link to citations by index (0-based).
- Use "confidence": "high" only for well-established facts.
- Never fabricate URLs — if unsure, omit the URL field.
- The response MUST be valid JSON — no markdown code fences, no explanatory text outside the JSON.
"""


class OpenAIResearchProvider(ResearchProvider):
    """OpenAI research provider using GPT-4o."""

    def __init__(self, api_key: str, model: str | None = None):
        self._client = AsyncOpenAI(api_key=api_key)
        self._default_model = model or "gpt-4o"

    def provider_name(self) -> str:
        return "openai"

    def model_name(self) -> str:
        return self._default_model

    def supported_models(self) -> list[dict]:
        return list(MODELS.values())

    async def is_available(self) -> bool:
        """Quick check: list models to verify API key works."""
        try:
            await self._client.models.list()
            return True
        except Exception:
            return False

    async def research(self, request: ResearchRunRequest) -> str:
        """
        Execute research via OpenAI Chat Completions API.
        Returns raw JSON string response.
        """
        depth = request.outputPrefs.get("depth", "standard") if hasattr(request, "outputPrefs") else "standard"
        depth_key = depth if depth in DEPTH_CONFIG else "standard"
        config = DEPTH_CONFIG[depth_key]

        model = config["model"]
        if request.provider and request.provider.get("model"):
            model = request.provider["model"]

        user_prompt = self._build_user_prompt(request)

        start_time = time.monotonic()
        try:
            response = await self._client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=config["max_output_tokens"],
                temperature=config["temperature"],
                response_format={"type": "json_object"},
            )

            duration_ms = int((time.monotonic() - start_time) * 1000)
            result = response.choices[0].message.content

            logger.info(
                "openai_research_complete",
                model=model,
                duration_ms=duration_ms,
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
            )

            return result

        except OpenAIRateLimitError as e:
            raise RateLimitError(retry_after_seconds=60) from e
        except OpenAIAuthError as e:
            raise AuthenticationError("openai") from e
        except Exception as e:
            raise ProviderError("OPENAI_ERROR", str(e), recoverable=False) from e

    async def research_stream(self, request: ResearchRunRequest) -> AsyncIterator[ResearchChunk]:
        """Stream research output for real-time progress updates."""
        depth = "standard"
        config = DEPTH_CONFIG[depth]
        model = config["model"]
        user_prompt = self._build_user_prompt(request)

        try:
            stream = await self._client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=config["max_output_tokens"],
                temperature=config["temperature"],
                stream=True,
            )

            buffer = ""
            async for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    buffer += delta
                    yield ResearchChunk(type="text", content=delta)

            yield ResearchChunk(type="done", content=buffer)

        except OpenAIRateLimitError as e:
            raise RateLimitError(retry_after_seconds=60) from e
        except OpenAIAuthError as e:
            raise AuthenticationError("openai") from e

    def _build_user_prompt(self, request: ResearchRunRequest) -> str:
        """Build the user prompt from the research request."""
        parts = [f'Research the following topic: "{request.topic}"']

        if hasattr(request, "audience") and request.audience:
            parts.append(f"Target audience: {request.audience}")

        if hasattr(request, "tone") and request.tone:
            parts.append(f"Tone: {request.tone}")

        if hasattr(request, "scope") and request.scope:
            scope = request.scope
            if scope.get("timeRange"):
                parts.append(f"Time range: {scope['timeRange']}")
            if scope.get("geography"):
                parts.append(f"Geography: {scope['geography']}")
            if scope.get("mustCover"):
                parts.append(f"Must cover: {', '.join(scope['mustCover'])}")
            if scope.get("excludedTopics"):
                parts.append(f"Exclude: {', '.join(scope['excludedTopics'])}")

        if hasattr(request, "outputPrefs") and request.outputPrefs:
            prefs = request.outputPrefs
            max_sections = prefs.get("maxSections", 8)
            parts.append(f"Maximum sections: {max_sections}")
            if prefs.get("includeVisualQueries", True):
                parts.append("Include visual media suggestions for each section.")
            if prefs.get("includeCitations", True):
                parts.append("Include citations with URLs where available.")

        return "\n".join(parts)
```

---

## 3) Token Cost Tracking

The provider extracts usage from the response and passes it up:

```python
# After successful call:
metrics = {
    "duration_ms": duration_ms,
    "input_tokens": response.usage.prompt_tokens,
    "output_tokens": response.usage.completion_tokens,
    "estimated_cost_usd": (
        response.usage.prompt_tokens / 1000 * MODELS[model]["cost_per_1k_input"]
        + response.usage.completion_tokens / 1000 * MODELS[model]["cost_per_1k_output"]
    ),
}
```

These metrics are stored in the `ResearchRun` row.

---

## 4) Testing

### Unit test with mocked API
```python
# tests/unit/test_openai_provider.py
import pytest
from unittest.mock import AsyncMock, patch
from app.providers.openai_provider import OpenAIResearchProvider

@pytest.fixture
def provider():
    return OpenAIResearchProvider(api_key="test-key")

@pytest.fixture
def mock_request():
    return ResearchRunRequest(topic="Artificial Intelligence", ...)

@pytest.mark.asyncio
async def test_research_returns_json(provider, mock_request):
    mock_response = AsyncMock()
    mock_response.choices = [Mock(message=Mock(content='{"title": "AI", "sections": []}'))]
    mock_response.usage = Mock(prompt_tokens=100, completion_tokens=200)

    with patch.object(provider._client.chat.completions, 'create', return_value=mock_response):
        result = await provider.research(mock_request)
        data = json.loads(result)
        assert "title" in data

@pytest.mark.asyncio
async def test_rate_limit_raises_correct_error(provider, mock_request):
    with patch.object(provider._client.chat.completions, 'create', side_effect=OpenAIRateLimitError("rate limited")):
        with pytest.raises(RateLimitError):
            await provider.research(mock_request)
```
