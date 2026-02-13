# 04 — Gemini Research Provider (Future)

> Stub for future Google Gemini research provider.  
> Status: 🔮 **Planned — NOT wired into the registry yet.**

---

## 1) When to Implement
- After OpenAI and Claude providers are stable
- When Google Gemini offers competitive pricing or unique features (e.g., multimodal research)
- Estimated effort: 1–2 days

---

## 2) Implementation Skeleton

File: `apps/backend/app/providers/gemini_provider.py`

```python
"""Google Gemini research provider (future)."""

from typing import AsyncIterator
import google.generativeai as genai

from app.providers.base import (
    ResearchProvider, ResearchChunk, ProviderError,
    RateLimitError, AuthenticationError,
)
from app.models.research import ResearchRunRequest

MODELS = {
    "gemini-2.0-flash": {
        "id": "gemini-2.0-flash",
        "name": "Gemini 2.0 Flash",
        "context_window": 1_048_576,
        "max_output_tokens": 8_192,
        "cost_per_1k_input": 0.00035,
        "cost_per_1k_output": 0.0015,
    },
    "gemini-2.5-pro": {
        "id": "gemini-2.5-pro",
        "name": "Gemini 2.5 Pro",
        "context_window": 1_048_576,
        "max_output_tokens": 65_536,
        "cost_per_1k_input": 0.00125,
        "cost_per_1k_output": 0.01,
    },
}


class GeminiResearchProvider(ResearchProvider):

    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        genai.configure(api_key=api_key)
        self._model_name = model
        self._model = genai.GenerativeModel(model)

    def provider_name(self) -> str:
        return "google"

    def model_name(self) -> str:
        return self._model_name

    def supported_models(self) -> list[dict]:
        return list(MODELS.values())

    async def is_available(self) -> bool:
        try:
            response = await self._model.generate_content_async("ping")
            return True
        except Exception:
            return False

    async def research(self, request: ResearchRunRequest) -> str:
        raise NotImplementedError("Gemini provider not yet implemented")

    async def research_stream(self, request: ResearchRunRequest) -> AsyncIterator[ResearchChunk]:
        raise NotImplementedError("Gemini provider not yet implemented")
```

---

## 3) Key Differences from OpenAI

| Concern                | OpenAI                        | Gemini                            |
|------------------------|-------------------------------|-----------------------------------|
| SDK                    | `openai`                      | `google-generativeai`             |
| JSON mode              | `response_format`             | `response_mime_type: application/json` |
| Context window         | 128K                          | 1M+ (enormous)                    |
| Streaming              | Server-sent events            | `stream=True` on generate         |
| Multimodal             | Vision only                   | Vision + audio (future potential) |
| Pricing                | Higher                        | Often cheaper per token           |

---

## 4) TODO
- [ ] Install `google-generativeai` SDK: add to `pyproject.toml`
- [ ] Implement `research()` with Gemini GenerateContent API
- [ ] Implement `research_stream()` with streaming
- [ ] Handle Gemini's JSON output mode (`response_mime_type`)
- [ ] Create `gemini_normalizer.py`
- [ ] Add to `init_providers()` in registry
- [ ] Write unit tests
- [ ] Explore multimodal features for enhanced research
