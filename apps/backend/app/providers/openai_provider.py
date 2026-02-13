"""OpenAI research provider — GPT-5 mini based research."""

from __future__ import annotations

import structlog
from openai import APIError, AsyncOpenAI
from openai import RateLimitError as OpenAIRateLimitError

from app.providers.base import (
    AuthenticationError,
    ProviderError,
    ProviderResult,
    RateLimitError,
    ResearchProvider,
)
from app.utils.secrets import get_api_key

logger = structlog.get_logger()

SYSTEM_PROMPT = """You are a world-class research assistant
creating content for presentation slides.

Given a topic, produce a comprehensive JSON research report.

OUTPUT FORMAT (strict JSON, no markdown wrapping):
{
  "title": "Presentation-ready Title",
  "summary": "2-3 sentence executive summary",
  "sections": [
    {
      "heading": "Section Title",
      "summaryBullets": ["Point 1", "Point 2", "Point 3"],
      "claims": [
        {
          "text": "Factual claim text",
          "citationIds": [0],
          "confidence": "high"
        }
      ],
      "keyDates": ["1990: Event description"],
      "visualSuggestions": [
        {
          "type": "image",
          "query": "Wikimedia Commons search query",
          "preferredSource": "wikimedia",
          "whyThisVisual": "Brief reasoning",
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
      "author": "Author Name",
      "snippet": "Brief excerpt"
    }
  ]
}

RULES:
1. Respond with ONLY valid JSON — no markdown, no commentary, no code fences.
2. Each section: 3-5 summary bullets, each under 80 characters.
3. Citations: include real, verifiable URLs when possible.
4. Visual suggestions: craft Wikimedia Commons search queries.
   Each section must include at least 1 visual suggestion.
5. Confidence levels:
   "high" (well-established),
   "medium" (generally accepted),
   "low" (disputed/uncertain).
6. Prioritize high-level facts, trends, and major causal relationships.
7. Avoid tangential subtopics and narrow trivia unless directly tied to the topic.
8. Keep section progression coherent and anchored to the main question.
9. Be comprehensive but concise."""

DEPTH_MAP = {
    "quick": {"model": "gpt-5-mini", "max_tokens": 2000, "max_sections": 4},
    "standard": {"model": "gpt-5-mini", "max_tokens": 4000, "max_sections": 8},
    "deep": {"model": "gpt-5-mini", "max_tokens": 8000, "max_sections": 12},
}


class OpenAIResearchProvider(ResearchProvider):
    """OpenAI GPT-5 mini research provider."""

    def __init__(self) -> None:
        self._api_key = get_api_key("openai")
        self._client: AsyncOpenAI | None = None
        self._depth = "standard"

    def _get_client(self) -> AsyncOpenAI:
        if self._client is None:
            if not self._api_key:
                raise AuthenticationError("openai", "No OpenAI API key found in Keychain")
            self._client = AsyncOpenAI(api_key=self._api_key)
        return self._client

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
        self._depth = depth
        config = DEPTH_MAP.get(depth, DEPTH_MAP["standard"])

        user_prompt = self._build_user_prompt(
            topic, audience, tone, scope, max_sections
        )

        logger.info(
            "openai_research_start",
            topic=topic,
            model=config["model"],
            depth=depth,
        )

        try:
            client = self._get_client()
            response = await client.chat.completions.create(
                model=config["model"],
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=config["max_tokens"],
                temperature=0.3,
                response_format={"type": "json_object"},
            )
        except OpenAIRateLimitError as e:
            raise RateLimitError("openai") from e
        except APIError as e:
            raise ProviderError(str(e), "openai") from e

        raw_text = response.choices[0].message.content or ""
        usage = None
        if response.usage:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }

        logger.info(
            "openai_research_complete",
            model=config["model"],
            tokens=usage,
            output_len=len(raw_text),
        )

        return ProviderResult(
            raw_text=raw_text,
            model=config["model"],
            provider="openai",
            token_usage=usage,
        )

    def _build_user_prompt(
        self,
        topic: str,
        audience: str,
        tone: str,
        scope: str | None,
        max_sections: int,
    ) -> str:
        parts = [f"Research topic: {topic}"]
        parts.append(f"Target audience: {audience}")
        parts.append(f"Tone: {tone}")
        if scope:
            parts.append(f"Scope/focus: {scope}")
        parts.append(f"Create up to {max_sections} sections.")
        parts.append("Include at least one section-relevant Wikimedia Commons image query per section.")
        parts.append("Include citations with real URLs where possible.")
        parts.append("Stay focused on high-level facts and avoid off-topic detail.")
        return "\n".join(parts)

    @property
    def provider_name(self) -> str:
        return "openai"

    @property
    def model_name(self) -> str:
        config = DEPTH_MAP.get(self._depth, DEPTH_MAP["standard"])
        return config["model"]

    def is_available(self) -> bool:
        return self._api_key is not None and len(self._api_key) > 10
