# 04 — Claude Research Provider (Future)

> Stub for future Anthropic Claude research provider.  
> Status: 🔮 **Planned — NOT wired into the registry yet.**

---

## 1) When to Implement
- After OpenAI provider is fully working and tested end-to-end
- When a user specifically requests Claude as an alternative
- Estimated effort: 1–2 days (matching OpenAI provider pattern)

---

## 2) Implementation Skeleton

File: `apps/backend/app/providers/claude_provider.py`

```python
"""Anthropic Claude research provider (future)."""

from typing import AsyncIterator
from anthropic import AsyncAnthropic

from app.providers.base import (
    ResearchProvider, ResearchChunk, ProviderError,
    RateLimitError, AuthenticationError,
)
from app.models.research import ResearchRunRequest

MODELS = {
    "claude-sonnet-4-20250514": {
        "id": "claude-sonnet-4-20250514",
        "name": "Claude Sonnet 4",
        "context_window": 200_000,
        "max_output_tokens": 8_192,
        "cost_per_1k_input": 0.003,
        "cost_per_1k_output": 0.015,
    },
}


class ClaudeResearchProvider(ResearchProvider):

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514"):
        self._client = AsyncAnthropic(api_key=api_key)
        self._model = model

    def provider_name(self) -> str:
        return "anthropic"

    def model_name(self) -> str:
        return self._model

    def supported_models(self) -> list[dict]:
        return list(MODELS.values())

    async def is_available(self) -> bool:
        try:
            # Simple test: send a minimal message
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=10,
                messages=[{"role": "user", "content": "ping"}],
            )
            return True
        except Exception:
            return False

    async def research(self, request: ResearchRunRequest) -> str:
        raise NotImplementedError("Claude provider not yet implemented")

    async def research_stream(self, request: ResearchRunRequest) -> AsyncIterator[ResearchChunk]:
        raise NotImplementedError("Claude provider not yet implemented")
```

---

## 3) Key Differences from OpenAI

| Concern                | OpenAI                        | Claude                        |
|------------------------|-------------------------------|-------------------------------|
| SDK                    | `openai` (AsyncOpenAI)        | `anthropic` (AsyncAnthropic)  |
| JSON mode              | `response_format: json_object`| Use XML tags or tool_use      |
| Streaming              | `stream=True` on completions  | `stream=True` on messages     |
| Context window         | 128K                          | 200K (leverage for deep mode) |
| System prompt          | `messages[0].role="system"`   | `system=` parameter           |
| Rate limit header      | `x-ratelimit-*`               | `retry-after`                 |

---

## 4) Normalizer Note
When implemented, create `apps/backend/app/normalizers/claude_normalizer.py`. Claude may return slightly different JSON structure — the normalizer handles this.

---

## 5) TODO
- [ ] Install `anthropic` SDK: add to `pyproject.toml`
- [ ] Implement `research()` with Claude Messages API
- [ ] Implement `research_stream()` with streaming
- [ ] Adapt system prompt for Claude's preferences (XML tags for structure)
- [ ] Create `claude_normalizer.py`
- [ ] Add to `init_providers()` in registry
- [ ] Write unit tests with mocked API
- [ ] Test with real API key end-to-end
