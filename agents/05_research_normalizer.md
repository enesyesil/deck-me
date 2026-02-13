# 05 — Research Normalizer

> Implementation guide for converting raw LLM responses into canonical ResearchSnapshot.  
> Each provider gets its own normalizer. This file covers the base pattern + OpenAI normalizer.

---

## 1) Architecture

```
Provider.research()  →  raw string  →  Normalizer.normalize()  →  ResearchSnapshot
                                              │
                                         Parse JSON
                                         Extract sections
                                         Extract citations
                                         Extract visuals
                                         Validate schema
                                         Generate warnings
```

---

## 2) Base Normalizer

File: `apps/backend/app/normalizers/base.py`

```python
"""Abstract base normalizer."""

from abc import ABC, abstractmethod
from app.models.research import ResearchSnapshot, ResearchRunRequest, ProviderInfo


class NormalizationError(Exception):
    """Raised when normalization fails irrecoverably."""
    def __init__(self, message: str, raw_output: str = ""):
        self.raw_output = raw_output
        super().__init__(message)


class BaseNormalizer(ABC):
    """
    Base class for all research normalizers.

    Contract:
    - normalize() MUST return a valid ResearchSnapshot
    - If the raw output is malformed, return a snapshot with warnings (not an exception)
    - Only raise NormalizationError for completely unusable output
    - The normalizer MUST NOT call any external APIs
    - The normalizer is stateless and side-effect free
    """

    @abstractmethod
    async def normalize(
        self,
        raw_output: str,
        request: ResearchRunRequest,
        provider_info: ProviderInfo,
    ) -> ResearchSnapshot:
        """
        Convert raw LLM output to canonical ResearchSnapshot.

        Args:
            raw_output: Raw string from provider (JSON or markdown)
            request: Original research request
            provider_info: Provider name and model

        Returns:
            Validated ResearchSnapshot

        Raises:
            NormalizationError: Only if output is completely unusable
        """
        ...
```

---

## 3) OpenAI Normalizer (Full Implementation)

File: `apps/backend/app/normalizers/openai_normalizer.py`

```python
"""Normalizer for OpenAI GPT responses."""

import json
import structlog
from datetime import datetime, timezone

from app.normalizers.base import BaseNormalizer, NormalizationError
from app.models.research import (
    ResearchSnapshot, ResearchSection, Citation, VisualSuggestion,
    ResearchClaim, ResearchRunRequest, ProviderInfo,
)
from app.utils.ids import generate_id

logger = structlog.get_logger()


class OpenAINormalizer(BaseNormalizer):

    async def normalize(
        self,
        raw_output: str,
        request: ResearchRunRequest,
        provider_info: ProviderInfo,
    ) -> ResearchSnapshot:
        warnings: list[str] = []

        # ─── Step 1: Parse JSON ───────────────────────
        data = self._parse_json(raw_output, warnings)
        if data is None:
            raise NormalizationError(
                "Could not parse LLM output as JSON", raw_output=raw_output
            )

        # ─── Step 2: Extract title ────────────────────
        title = data.get("title", request.topic)
        if not title or len(title) < 3:
            title = request.topic
            warnings.append("Title missing or too short; using topic as title")

        # ─── Step 3: Extract summary ──────────────────
        summary = data.get("summary", "")
        if len(summary) > 500:
            summary = summary[:497] + "..."
            warnings.append("Summary truncated to 500 characters")

        # ─── Step 4: Extract citations ────────────────
        raw_citations = data.get("citations", [])
        citations = self._normalize_citations(raw_citations, warnings)

        # ─── Step 5: Extract sections ─────────────────
        raw_sections = data.get("sections", [])
        sections = self._normalize_sections(raw_sections, citations, warnings)

        if not sections:
            # Last resort: create a single section from raw content
            sections = [ResearchSection(
                heading=title,
                summary_bullets=[summary[:160] if summary else "Research content available"],
                claims=[],
                visual_suggestions=[],
            )]
            warnings.append("No sections found; created fallback section from summary")

        # ─── Step 6: Generate report markdown ────────
        report_md = self._generate_markdown(title, summary, sections, citations)

        # ─── Step 7: Build snapshot ───────────────────
        snapshot = ResearchSnapshot(
            title=title,
            provider=provider_info,
            request=request.model_dump(),
            report_markdown=report_md,
            sections=sections,
            citations=citations,
            warnings=warnings,
        )

        logger.info(
            "normalization_complete",
            snapshot_id=snapshot.id,
            sections=len(sections),
            citations=len(citations),
            warnings=len(warnings),
        )

        return snapshot

    # ─── Private Helpers ──────────────────────────────

    def _parse_json(self, raw: str, warnings: list[str]) -> dict | None:
        """Parse raw output as JSON. Handles common LLM quirks."""
        # Strip markdown code fences if present
        cleaned = raw.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            warnings.append(f"JSON parse error: {e}")
            # Try to find JSON object in the text
            start = cleaned.find("{")
            end = cleaned.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(cleaned[start:end])
                except json.JSONDecodeError:
                    pass
            return None

    def _normalize_citations(
        self, raw: list[dict], warnings: list[str]
    ) -> list[Citation]:
        """Parse and validate citations."""
        citations = []
        for i, c in enumerate(raw):
            try:
                citation = Citation(
                    url=c.get("url", ""),
                    title=c.get("title", f"Source {i + 1}"),
                    publisher=c.get("publisher", "Unknown"),
                    author=c.get("author"),
                    snippet=c.get("snippet", "")[:240] if c.get("snippet") else None,
                )
                citations.append(citation)
            except Exception as e:
                warnings.append(f"Skipped malformed citation {i}: {e}")
        return citations

    def _normalize_sections(
        self,
        raw: list[dict],
        citations: list[Citation],
        warnings: list[str],
    ) -> list[ResearchSection]:
        """Parse and validate sections."""
        sections = []
        for i, s in enumerate(raw):
            try:
                # Extract bullets
                bullets = s.get("summaryBullets", s.get("summary_bullets", []))
                if isinstance(bullets, str):
                    bullets = [bullets]
                bullets = [b[:160] for b in bullets if b]  # truncate long bullets

                if len(bullets) < 3:
                    # Pad with content if available
                    content = s.get("content", s.get("body", ""))
                    if content and len(bullets) < 3:
                        sentences = content.split(". ")
                        for sent in sentences:
                            if len(bullets) >= 3:
                                break
                            if sent.strip():
                                bullets.append(sent.strip()[:160])

                if not bullets:
                    warnings.append(f"Section {i} has no bullets; skipping")
                    continue

                # Extract claims
                raw_claims = s.get("claims", [])
                claims = []
                for rc in raw_claims:
                    try:
                        claims.append(ResearchClaim(
                            text=rc.get("text", ""),
                            citation_ids=[str(cid) for cid in rc.get("citationIds", rc.get("citation_ids", []))],
                            confidence=rc.get("confidence", "med"),
                        ))
                    except Exception:
                        pass

                # Extract visual suggestions
                raw_visuals = s.get("visualSuggestions", s.get("visual_suggestions", []))
                visuals = []
                for rv in raw_visuals:
                    try:
                        visuals.append(VisualSuggestion(
                            type=rv.get("type", "image"),
                            query=rv.get("query", s.get("heading", "research image")),
                            preferred_source=rv.get("preferredSource", "wikimedia"),
                            why_this_visual=rv.get("whyThisVisual", "Visual representation")[:120],
                            placement_hint=rv.get("placementHint", "support"),
                        ))
                    except Exception:
                        pass

                section = ResearchSection(
                    heading=s.get("heading", f"Section {i + 1}"),
                    summary_bullets=bullets[:8],
                    key_dates=s.get("keyDates", s.get("key_dates", [])),
                    claims=claims,
                    visual_suggestions=visuals,
                )
                sections.append(section)

            except Exception as e:
                warnings.append(f"Failed to normalize section {i}: {e}")

        return sections

    def _generate_markdown(
        self,
        title: str,
        summary: str,
        sections: list[ResearchSection],
        citations: list[Citation],
    ) -> str:
        """Generate human-readable markdown report from structured data."""
        lines = [f"# {title}", "", summary, ""]

        for section in sections:
            lines.append(f"## {section.heading}")
            lines.append("")
            for bullet in section.summary_bullets:
                lines.append(f"- {bullet}")
            lines.append("")

        if citations:
            lines.append("## Sources")
            lines.append("")
            for i, c in enumerate(citations):
                if c.url:
                    lines.append(f"{i + 1}. [{c.title}]({c.url}) — {c.publisher}")
                else:
                    lines.append(f"{i + 1}. {c.title} — {c.publisher}")
            lines.append("")

        return "\n".join(lines)
```

---

## 4) Testing the Normalizer

```python
# tests/unit/test_normalizer.py
import pytest
from app.normalizers.openai_normalizer import OpenAINormalizer
from app.models.research import ResearchRunRequest, ProviderInfo

@pytest.fixture
def normalizer():
    return OpenAINormalizer()

@pytest.fixture
def provider_info():
    return ProviderInfo(id="openai", model="gpt-4o")

@pytest.fixture
def sample_request():
    return ResearchRunRequest(topic="Artificial Intelligence")

@pytest.mark.asyncio
async def test_valid_json_normalizes_correctly(normalizer, sample_request, provider_info):
    raw = '{"title": "AI", "summary": "Overview of AI", "sections": [{"heading": "Intro", "summaryBullets": ["Point 1", "Point 2", "Point 3"]}], "citations": []}'
    snapshot = await normalizer.normalize(raw, sample_request, provider_info)
    assert snapshot.title == "AI"
    assert len(snapshot.sections) == 1
    assert len(snapshot.warnings) == 0

@pytest.mark.asyncio
async def test_malformed_json_raises_error(normalizer, sample_request, provider_info):
    raw = "this is not json at all"
    with pytest.raises(NormalizationError):
        await normalizer.normalize(raw, sample_request, provider_info)

@pytest.mark.asyncio
async def test_missing_sections_creates_fallback(normalizer, sample_request, provider_info):
    raw = '{"title": "AI", "summary": "Overview of AI", "sections": [], "citations": []}'
    snapshot = await normalizer.normalize(raw, sample_request, provider_info)
    assert len(snapshot.sections) == 1  # fallback section created
    assert len(snapshot.warnings) > 0

@pytest.mark.asyncio
async def test_code_fenced_json_handled(normalizer, sample_request, provider_info):
    raw = '```json\n{"title": "AI", "sections": [{"heading": "X", "summaryBullets": ["a","b","c"]}]}\n```'
    snapshot = await normalizer.normalize(raw, sample_request, provider_info)
    assert snapshot.title == "AI"
```
