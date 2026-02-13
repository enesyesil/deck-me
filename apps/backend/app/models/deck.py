"""Deck / Slide domain models — Pydantic v2."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from app.utils.ids import generate_id


class VisualSlot(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("visual_slot"))
    query: str
    placement: str = "support"  # hero | support | background
    resolved_asset_id: str | None = None
    resolved_url: str | None = None
    resolved_local_path: str | None = None
    attribution: str | None = None


class Slide(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("slide"))
    type: str  # title | content | two_column | media | timeline | bibliography
    title: str
    bullets: list[str] = []
    speaker_notes: str = ""
    visual_slots: list[VisualSlot] = []
    order: int = 0


class SlidePlan(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("slide_plan"))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    snapshot_id: str
    theme_id: str = "minimal-classic"
    max_slides: int = 30
    max_words_per_slide: int = 45
    visual_density: str = "high"
    slides: list[Slide] = []


class DeckCreateRequest(BaseModel):
    snapshot_id: str
    theme_id: str = "minimal-classic"
    max_slides: int = 30
    max_words_per_slide: int = 45
    visual_density: str = "high"

    class Config:
        populate_by_name = True


class DeckArtifact(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("deck"))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    plan_id: str
    snapshot_id: str
    status: str = "pending"
    preview_html_path: str | None = None
    exported_pdf_path: str | None = None
    media_assets: list[dict] = []  # type: ignore[type-arg]
    warnings: list[str] = []
    error: dict | None = None  # type: ignore[type-arg]
