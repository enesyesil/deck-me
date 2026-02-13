"""Provider registry — discovers and manages available providers."""

from __future__ import annotations

import structlog

from app.providers.base import ResearchProvider, AuthenticationError
from app.providers.openai_provider import OpenAIResearchProvider

logger = structlog.get_logger()

_providers: dict[str, ResearchProvider] = {}


def init_providers() -> None:
    """Discover and register available providers."""
    global _providers
    _providers = {}

    # OpenAI
    openai = OpenAIResearchProvider()
    if openai.is_available():
        _providers["openai"] = openai
        logger.info("provider_registered", name="openai", model=openai.model_name)
    else:
        logger.warning("provider_unavailable", name="openai", reason="No API key")

    logger.info("providers_ready", count=len(_providers), names=list(_providers.keys()))


def get_provider(name: str) -> ResearchProvider:
    """Get a provider by name."""
    provider = _providers.get(name)
    if provider is None:
        available = list(_providers.keys())
        raise AuthenticationError(
            name,
            f"Provider '{name}' not available. Available: {available}",
        )
    return provider


def list_providers() -> list[str]:
    """List names of all available providers."""
    return list(_providers.keys())
