"""Research domain models — Pydantic v2."""

from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field, field_validator

from app.utils.ids import generate_id


# ─── Request Models ────────────────────────────────


class OutputPrefs(BaseModel):
    max_sections: int = Field(default=8, alias="maxSections")
    include_citations: bool = Field(default=True, alias="includeCitations")
    include_visual_queries: bool = Field(default=True, alias="includeVisualQueries")

    class Config:
        populate_by_name = True


class ResearchRunRequest(BaseModel):
    topic: str
    audience: str = "general"
    tone: str = "neutral"
    scope: str | None = None
    provider: str = "openai"
    depth: str = "standard"
    output_prefs: OutputPrefs = Field(default_factory=OutputPrefs, alias="outputPrefs")

    class Config:
        populate_by_name = True

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, v: str) -> str:
        import re

        v = re.sub(r"<[^>]+>", "", v).strip()
        if len(v) < 5:
            raise ValueError("Topic must be at least 5 characters")
        if len(v) > 500:
            v = v[:500]
        return v


# ─── Snapshot Models ───────────────────────────────


class Citation(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("citation"))
    url: str
    title: str = ""
    publisher: str = ""
    author: str = ""
    snippet: str = ""


class Claim(BaseModel):
    text: str
    citation_ids: list[int] = Field(default_factory=list, alias="citationIds")
    confidence: str = "medium"

    class Config:
        populate_by_name = True


class VisualSuggestion(BaseModel):
    type: str  # image | map | timeline | chart
    query: str
    preferred_source: str = Field(default="wikimedia", alias="preferredSource")
    why_this_visual: str = Field(default="", alias="whyThisVisual")
    placement_hint: str = Field(default="support", alias="placementHint")

    class Config:
        populate_by_name = True


class ResearchSection(BaseModel):
    heading: str
    summary_bullets: list[str] = Field(default_factory=list, alias="summaryBullets")
    claims: list[Claim] = []
    key_dates: list[str] = Field(default_factory=list, alias="keyDates")
    visual_suggestions: list[VisualSuggestion] = Field(
        default_factory=list, alias="visualSuggestions"
    )

    class Config:
        populate_by_name = True


class ProviderInfo(BaseModel):
    id: str
    model: str


class ResearchSnapshot(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("research_snapshot"))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    title: str
    summary: str = ""
    provider: ProviderInfo
    request: dict = Field(default_factory=dict)  # type: ignore[type-arg]
    sections: list[ResearchSection]
    citations: list[Citation] = []
    warnings: list[str] = []
    quality_score: float | None = Field(default=None, alias="qualityScore")
    research_mode: str = Field(default="single_pass", alias="researchMode")
    iteration_count: int = Field(default=0, alias="iterationCount")
    token_usage: dict | None = Field(default=None, alias="tokenUsage")  # type: ignore[type-arg]

    class Config:
        populate_by_name = True

    @field_validator("sections")
    @classmethod
    def at_least_one_section(cls, v: list[ResearchSection]) -> list[ResearchSection]:
        if not v:
            raise ValueError("Snapshot must have at least 1 section")
        return v
