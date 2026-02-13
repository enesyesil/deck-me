# 04 — Research Provider Interface

> Canonical interface contract for all research providers.  
> Every provider (OpenAI, Claude, Gemini) MUST implement this interface.  
> Downstream consumers (normalizer, planner, renderer) NEVER see provider-specific types.

---

## 1) Abstract Base Class

File: `apps/backend/app/providers/base.py`

```python
"""Abstract base class for research providers."""

from abc import ABC, abstractmethod
from typing import AsyncIterator
from dataclasses import dataclass
from app.models.research import ResearchRunRequest


@dataclass
class ResearchChunk:
    """A chunk of streaming research output."""
    type: str              # "text" | "section_start" | "citation" | "progress" | "done"
    content: str           # the actual content
    metadata: dict = None  # optional per-chunk metadata


class ProviderError(Exception):
    """Base exception for all provider errors."""
    def __init__(self, code: str, message: str, recoverable: bool = True):
        self.code = code
        self.message = message
        self.recoverable = recoverable
        super().__init__(message)


class RateLimitError(ProviderError):
    """Raised when provider rate-limits us."""
    def __init__(self, retry_after_seconds: int = 60):
        self.retry_after = retry_after_seconds
        super().__init__("RATE_LIMITED", f"Rate limited. Retry after {retry_after_seconds}s", recoverable=True)


class AuthenticationError(ProviderError):
    """Raised when API key is invalid or missing."""
    def __init__(self, provider: str):
        super().__init__("AUTH_ERROR", f"Invalid or missing API key for {provider}", recoverable=False)


class ResearchProvider(ABC):
    """
    Abstract base class for all research providers.

    Contract:
    - research() returns raw text/JSON output from the LLM
    - research_stream() yields ResearchChunk objects for progressive UI
    - The provider is responsible for:
      - Building the prompt from ResearchRunRequest
      - Calling the LLM API
      - Handling retries for transient errors
      - Returning raw output (normalization happens in a separate step)
    - The provider MUST NOT:
      - Return provider-specific SDK objects
      - Import from normalizers/ or planner/
      - Store state between calls (stateless)
    """

    @abstractmethod
    async def research(self, request: ResearchRunRequest) -> str:
        """
        Execute research and return raw LLM response as a string.

        Args:
            request: The full research request with topic, scope, prefs, etc.

        Returns:
            Raw LLM response (may be JSON string or markdown, depending on prompt).

        Raises:
            ProviderError: on any provider-specific failure
            RateLimitError: on rate limiting
            AuthenticationError: on invalid credentials
        """
        ...

    @abstractmethod
    async def research_stream(self, request: ResearchRunRequest) -> AsyncIterator[ResearchChunk]:
        """
        Stream research output chunk by chunk.
        Used for real-time progress display in the UI.

        Yields:
            ResearchChunk objects with type and content.
            Final chunk has type="done".
        """
        ...

    @abstractmethod
    def provider_name(self) -> str:
        """Return provider identifier: 'openai' | 'anthropic' | 'google'"""
        ...

    @abstractmethod
    def model_name(self) -> str:
        """Return the model being used, e.g., 'gpt-4o'"""
        ...

    @abstractmethod
    async def is_available(self) -> bool:
        """
        Check if the provider is configured and reachable.
        Returns True if API key exists and a test call succeeds.
        """
        ...

    @abstractmethod
    def supported_models(self) -> list[dict]:
        """
        Return list of supported models with metadata.
        Each dict: {"id": "gpt-4o", "name": "GPT-4o", "context_window": 128000}
        """
        ...
```

---

## 2) Provider Registry

File: `apps/backend/app/providers/registry.py`

```python
"""Provider registry — singleton that manages all available providers."""

import structlog
from app.providers.base import ResearchProvider, AuthenticationError
from app.config import Settings
from app.utils.secrets import get_api_key

logger = structlog.get_logger()

_registry: dict[str, ResearchProvider] = {}


async def init_providers(settings: Settings) -> None:
    """Initialize all providers at startup. Non-fatal if a provider fails."""
    global _registry

    # OpenAI (primary)
    try:
        api_key = get_api_key("openai")
        if api_key:
            from app.providers.openai_provider import OpenAIResearchProvider
            provider = OpenAIResearchProvider(api_key=api_key)
            if await provider.is_available():
                _registry["openai"] = provider
                logger.info("provider_registered", provider="openai", model=provider.model_name())
            else:
                logger.warning("provider_unavailable", provider="openai")
        else:
            logger.warning("provider_no_key", provider="openai")
    except Exception as e:
        logger.error("provider_init_failed", provider="openai", error=str(e))

    # Claude (stub — future)
    # Gemini (stub — future)

    logger.info("providers_ready", count=len(_registry), providers=list(_registry.keys()))


def get_registry() -> dict[str, ResearchProvider]:
    return _registry


def get_provider(name: str) -> ResearchProvider:
    """Get a provider by name. Raises if not available."""
    provider = _registry.get(name)
    if not provider:
        available = list(_registry.keys())
        raise AuthenticationError(
            f"Provider '{name}' not available. Available: {available}"
        )
    return provider


def list_available() -> list[dict]:
    """Return info about all available providers."""
    return [
        {
            "id": name,
            "name": provider.provider_name(),
            "model": provider.model_name(),
            "models": provider.supported_models(),
        }
        for name, provider in _registry.items()
    ]
```

---

## 3) Provider Selection Logic

When the frontend sends a `ResearchRunRequest`:

```python
# In research_service.py
async def execute_run(self, run_id: str):
    run = await self.repo.get_research_run(run_id)
    request = ResearchRunRequest(**run.request_json)

    # 1. Resolve provider
    provider_id = request.provider.id if request.provider else self.settings.default_provider
    provider = get_provider(provider_id)

    # 2. Override model if specified
    if request.provider and request.provider.model:
        # provider.set_model(request.provider.model) — if provider supports it
        pass

    # 3. Execute
    raw_output = await provider.research(request)

    # 4. Normalize (separate step — see agent 05)
    from app.normalizers.openai_normalizer import OpenAINormalizer
    normalizer = OpenAINormalizer()
    snapshot = await normalizer.normalize(raw_output, request, provider)

    # 5. Save
    ...
```

---

## 4) Error Handling Contract

All providers MUST follow this error hierarchy:

```
ProviderError (base)
├── RateLimitError           → recoverable=True, includes retry_after
├── AuthenticationError      → recoverable=False
├── ContextLengthError       → recoverable=False (topic too complex)
├── NetworkError             → recoverable=True
└── UnexpectedProviderError  → recoverable=False (unexpected SDK errors)
```

**Retry Policy** (implemented in the provider, not the caller):

| Error Type          | Retries | Backoff           |
|---------------------|---------|-------------------|
| RateLimitError      | 3       | Respect retry_after header, else 60s |
| NetworkError        | 3       | Exponential: 1s, 2s, 4s |
| 5xx Server Error    | 2       | Exponential: 2s, 4s |
| AuthError           | 0       | Fail immediately |
| ContextLengthError  | 0       | Fail immediately |

---

## 5) Adding a New Provider (Checklist)

1. Create `apps/backend/app/providers/<name>_provider.py`
2. Implement all methods of `ResearchProvider` ABC
3. Add to `init_providers()` in `registry.py`
4. Add API key storage key in `utils/secrets.py`
5. Create `apps/backend/app/normalizers/<name>_normalizer.py`
6. Add provider-specific prompt templates in `apps/backend/prompts/`
7. Add to `supported_models` list
8. Write unit tests with mocked API responses in `tests/unit/test_<name>_provider.py`
9. Add the provider key name to `agents/11_secrets_storage_macos.md`
10. Update `docs/PROVIDER_INTERFACE.md`
