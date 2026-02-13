"""Research provider abstract base class + error hierarchy."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


# ─── Error Hierarchy ────────────────────────────────


class ProviderError(Exception):
    """Base error for all provider failures."""

    def __init__(self, message: str, provider: str = "unknown") -> None:
        self.provider = provider
        super().__init__(f"[{provider}] {message}")


class RateLimitError(ProviderError):
    """Provider rate-limited the request."""

    def __init__(self, provider: str, retry_after: float | None = None) -> None:
        self.retry_after = retry_after
        msg = "Rate limited"
        if retry_after:
            msg += f" (retry after {retry_after}s)"
        super().__init__(msg, provider)


class AuthenticationError(ProviderError):
    """API key is missing, invalid, or expired."""
    pass


class ContentFilterError(ProviderError):
    """Provider refused due to content policy."""
    pass


class ModelNotAvailableError(ProviderError):
    """Requested model is not available."""
    pass


# ─── Abstract Base Class ───────────────────────────


@dataclass
class ProviderResult:
    """Raw result from a research provider call."""

    raw_text: str
    model: str
    provider: str
    token_usage: dict | None = None  # type: ignore[type-arg]


class ResearchProvider(ABC):
    """Abstract interface for LLM research providers."""

    @abstractmethod
    async def research(
        self,
        topic: str,
        *,
        audience: str = "general",
        tone: str = "neutral",
        scope: str | None = None,
        depth: str = "standard",
        max_sections: int = 8,
    ) -> ProviderResult:
        """
        Run a research query and return raw text output.

        This raw output will be normalized by a separate normalizer.
        """
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """e.g. 'openai', 'anthropic', 'google'"""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """e.g. 'gpt-4o', 'claude-3.5-sonnet'"""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Whether the provider has valid credentials."""
        ...
