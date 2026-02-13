"""Research normalizer — converts raw LLM output to ResearchSnapshot."""

from __future__ import annotations

import json
import re
import structlog

from app.models.research import (
    ResearchSnapshot,
    ResearchSection,
    Citation,
    Claim,
    VisualSuggestion,
    ProviderInfo,
)

logger = structlog.get_logger()


class NormalizerError(Exception):
    """Failed to normalize LLM output."""
    pass


class OpenAINormalizer:
    """Normalize raw OpenAI JSON output to ResearchSnapshot."""

    def normalize(
        self,
        raw_text: str,
        *,
        provider_id: str,
        model: str,
        request_data: dict,  # type: ignore[type-arg]
        token_usage: dict | None = None,  # type: ignore[type-arg]
    ) -> ResearchSnapshot:
        """Parse raw JSON text into a ResearchSnapshot."""
        data = self._parse_json(raw_text)
        return self._build_snapshot(data, provider_id, model, request_data, token_usage)

    def _parse_json(self, raw_text: str) -> dict:  # type: ignore[type-arg]
        """Parse JSON with fallbacks for common LLM quirks."""
        text = raw_text.strip()

        # Strip markdown code fences if present
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*\n?", "", text)
            text = re.sub(r"\n?```\s*$", "", text)

        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.error("json_parse_failed", error=str(e), raw_len=len(raw_text))
            raise NormalizerError(f"Failed to parse LLM output as JSON: {e}") from e

    def _build_snapshot(
        self,
        data: dict,  # type: ignore[type-arg]
        provider_id: str,
        model: str,
        request_data: dict,  # type: ignore[type-arg]
        token_usage: dict | None,  # type: ignore[type-arg]
    ) -> ResearchSnapshot:
        """Build a ResearchSnapshot from parsed JSON data."""
        # Parse sections
        sections = []
        for s in data.get("sections", []):
            claims = [
                Claim(
                    text=c.get("text", ""),
                    citationIds=c.get("citationIds", []),
                    confidence=c.get("confidence", "medium"),
                )
                for c in s.get("claims", [])
            ]
            visuals = [
                VisualSuggestion(
                    type=v.get("type", "image"),
                    query=v.get("query", "").strip(),
                    preferredSource=v.get("preferredSource", "wikimedia"),
                    whyThisVisual=v.get("whyThisVisual", ""),
                    placementHint=v.get("placementHint", "support"),
                )
                for v in s.get("visualSuggestions", [])
                if v.get("query", "").strip()
            ]
            sections.append(
                ResearchSection(
                    heading=s.get("heading", "Untitled Section"),
                    summaryBullets=s.get("summaryBullets", []),
                    claims=claims,
                    keyDates=s.get("keyDates", []),
                    visualSuggestions=visuals,
                )
            )

        # Parse citations
        citations = [
            Citation(
                url=c.get("url", ""),
                title=c.get("title", ""),
                publisher=c.get("publisher", ""),
                author=c.get("author", ""),
                snippet=c.get("snippet", ""),
            )
            for c in data.get("citations", [])
        ]

        snapshot = ResearchSnapshot(
            title=data.get("title", "Untitled"),
            summary=data.get("summary", ""),
            provider=ProviderInfo(id=provider_id, model=model),
            request=request_data,
            sections=sections,
            citations=citations,
            tokenUsage=token_usage,
        )

        logger.info(
            "snapshot_normalized",
            snapshot_id=snapshot.id,
            sections=len(sections),
            citations=len(citations),
        )

        return snapshot
