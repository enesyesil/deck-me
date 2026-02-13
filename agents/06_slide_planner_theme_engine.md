# 06 — Slide Planner & Theme Engine

> Implementation guide for converting a ResearchSnapshot into a SlidePlan,  
> including layout assignment, theme selection, and LLM-assisted planning.

---

## 1) Pipeline Overview

```
ResearchSnapshot
       │
       ▼
┌─────────────────────┐
│  Slide Planner      │   Input: ResearchSnapshot + constraints
│  (LLM-assisted)     │   Output: ordered list of Slide objects
└─────────────────────┘
       │
       ▼
┌─────────────────────┐
│  Layout Engine      │   Assigns slide type (title, content, media, etc.)
│  (rule-based)       │   based on content characteristics
└─────────────────────┘
       │
       ▼
┌─────────────────────┐
│  Theme Resolver     │   Applies color palette, fonts, transitions
│  (JSON config)      │   from shared/themes/*.json
└─────────────────────┘
       │
       ▼
   SlidePlan (canonical model → saved to DB → sent to renderer)
```

---

## 2) Slide Planner (`app/planner/slide_planner.py`)

```python
"""LLM-assisted slide planner — converts ResearchSnapshot to SlidePlan."""

import json
import structlog
from app.models.research import ResearchSnapshot
from app.models.deck import SlidePlan, Slide, VisualSlot
from app.utils.ids import generate_id
from app.providers.prompt_loader import load_prompt, render_prompt
from app.config import get_settings

logger = structlog.get_logger()

PLANNER_SYSTEM_PROMPT = """You are a presentation design expert.
Given a research report, create an optimal slide plan.

OUTPUT FORMAT (strict JSON):
{
  "slides": [
    {
      "type": "title | content | two_column | media | timeline | bibliography",
      "title": "Slide title",
      "bullets": ["bullet 1", "bullet 2"],
      "speakerNotes": "What the presenter should say",
      "mediaQuery": "Wikimedia search query (if media slide)",
      "placementHint": "hero | support | background"
    }
  ]
}

RULES:
1. First slide MUST be type "title" with the presentation title and subtitle.
2. Last slide SHOULD be type "bibliography" if citations exist.
3. Media slides should alternate with content slides for visual rhythm.
4. Each content slide: 3-5 bullets, each under 80 characters.
5. Speaker notes: 2-3 sentences per slide.
6. Respect the max_slides constraint.
7. JSON only — no markdown, no commentary.
"""


class SlidePlanner:
    """Creates SlidePlan from ResearchSnapshot."""

    def __init__(self, llm_client=None):
        self._llm = llm_client  # optional: for LLM-assisted planning
        self._settings = get_settings()

    async def plan(
        self,
        snapshot: ResearchSnapshot,
        max_slides: int = 20,
        max_words_per_slide: int = 45,
        visual_density: str = "high",    # high | med | low
        theme_id: str = "minimal-classic",
    ) -> SlidePlan:
        """
        Create a SlidePlan from a ResearchSnapshot.

        Strategy:
        1. If LLM client available → use LLM-assisted planning
        2. Otherwise → use rule-based planning
        """
        if self._llm:
            slides = await self._llm_plan(snapshot, max_slides, visual_density)
        else:
            slides = self._rule_based_plan(snapshot, max_slides, visual_density)

        # Apply word limits
        slides = self._enforce_limits(slides, max_words_per_slide)

        plan = SlidePlan(
            snapshot_id=snapshot.id,
            theme_id=theme_id,
            max_slides=max_slides,
            max_words_per_slide=max_words_per_slide,
            visual_density=visual_density,
            slides=slides,
        )

        logger.info("slide_plan_created", plan_id=plan.id, slides=len(slides))
        return plan

    def _rule_based_plan(
        self,
        snapshot: ResearchSnapshot,
        max_slides: int,
        visual_density: str,
    ) -> list[Slide]:
        """Create slides using deterministic rules (no LLM needed)."""
        slides = []

        # Slide 1: Title
        slides.append(Slide(
            type="title",
            title=snapshot.title,
            bullets=[],
            speaker_notes=f"Welcome. Today we'll explore {snapshot.title}.",
            visual_slots=[],
        ))

        # Content slides: one per section (up to max_slides - 2)
        available_slots = max_slides - 2  # reserve for title + bibliography
        sections_to_use = snapshot.sections[:available_slots]

        for section in sections_to_use:
            # Decide slide type
            slide_type = self._infer_slide_type(section, visual_density)

            # Extract visual slots
            visual_slots = []
            if visual_density != "low" and section.visual_suggestions:
                for vs in section.visual_suggestions[:2]:
                    visual_slots.append(VisualSlot(
                        query=vs.query,
                        placement=vs.placement_hint,
                        resolved_asset_id=None,  # resolved later by media service
                    ))

            slides.append(Slide(
                type=slide_type,
                title=section.heading,
                bullets=section.summary_bullets[:5],
                speaker_notes=self._generate_speaker_notes(section),
                visual_slots=visual_slots,
            ))

        # Last slide: Bibliography (if citations exist)
        if snapshot.citations:
            citation_bullets = [
                f"{c.title} — {c.publisher}" for c in snapshot.citations[:10]
            ]
            slides.append(Slide(
                type="bibliography",
                title="Sources",
                bullets=citation_bullets,
                speaker_notes="Here are the sources used in this presentation.",
                visual_slots=[],
            ))

        return slides

    def _infer_slide_type(self, section, visual_density: str) -> str:
        """Determine slide type based on section content."""
        has_visuals = len(section.visual_suggestions) > 0
        has_dates = len(section.key_dates) > 0
        bullet_count = len(section.summary_bullets)

        if has_dates and len(section.key_dates) >= 3:
            return "timeline"
        if has_visuals and visual_density == "high":
            return "media"
        if bullet_count > 5:
            return "two_column"
        return "content"

    def _generate_speaker_notes(self, section) -> str:
        """Generate basic speaker notes from section content."""
        notes = f"This section covers {section.heading}."
        if section.claims:
            notes += f" Key point: {section.claims[0].text}"
        return notes

    def _enforce_limits(self, slides: list[Slide], max_words: int) -> list[Slide]:
        """Truncate bullets to word limit."""
        for slide in slides:
            trimmed = []
            for bullet in slide.bullets:
                words = bullet.split()
                if len(words) > max_words:
                    bullet = " ".join(words[:max_words]) + "..."
                trimmed.append(bullet)
            slide.bullets = trimmed
        return slides
```

---

## 3) Slide Model (`app/models/deck.py`)

```python
"""Canonical deck/slide models — Pydantic v2."""

from datetime import datetime, timezone
from pydantic import BaseModel, Field
from app.utils.ids import generate_id


class VisualSlot(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("visual_slot"))
    query: str                              # Wikimedia search query
    placement: str = "support"              # hero | support | background
    resolved_asset_id: str | None = None    # resolved after media search
    resolved_url: str | None = None
    resolved_local_path: str | None = None


class Slide(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("slide"))
    type: str                               # title | content | two_column | media | timeline | bibliography
    title: str
    bullets: list[str] = []
    speaker_notes: str = ""
    visual_slots: list[VisualSlot] = []
    order: int = 0                          # position in deck (0-indexed)


class SlidePlan(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("slide_plan"))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    snapshot_id: str
    theme_id: str = "minimal-classic"
    max_slides: int = 20
    max_words_per_slide: int = 45
    visual_density: str = "high"
    slides: list[Slide] = []


class DeckCreateRequest(BaseModel):
    snapshot_id: str
    theme_id: str = "minimal-classic"
    max_slides: int = 20
    max_words_per_slide: int = 45
    visual_density: str = "high"


class DeckArtifact(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("deck"))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    plan_id: str
    snapshot_id: str
    status: str = "pending"                # pending | generating | generated | exporting | error
    preview_html_path: str | None = None
    exported_pdf_path: str | None = None
    media_assets: list[dict] = []
    warnings: list[str] = []
    error: dict | None = None
```

---

## 4) Theme JSON Format (`shared/themes/`)

### Example: `minimal-classic.json`
```json
{
  "id": "minimal-classic",
  "name": "Minimal Classic",
  "description": "Clean, professional look with serif headings and sans-serif body.",

  "colors": {
    "background": "#FFFFFF",
    "text": "#333333",
    "heading": "#1A1A2E",
    "accent": "#2F81F7",
    "accentSecondary": "#E8F0FE",
    "muted": "#6B7280",
    "border": "#E5E7EB",
    "codeBackground": "#F3F4F6"
  },

  "fonts": {
    "heading": {
      "family": "Georgia, 'Times New Roman', serif",
      "weight": 700,
      "transform": "none"
    },
    "body": {
      "family": "'Inter', -apple-system, sans-serif",
      "weight": 400,
      "lineHeight": 1.6
    },
    "code": {
      "family": "'JetBrains Mono', monospace",
      "size": "0.85em"
    }
  },

  "slides": {
    "titleSlide": {
      "backgroundColor": "#1A1A2E",
      "textColor": "#FFFFFF",
      "accentColor": "#5B9CF7",
      "layout": "centered"
    },
    "contentSlide": {
      "backgroundColor": "#FFFFFF",
      "bulletStyle": "disc",
      "bulletColor": "#2F81F7"
    },
    "mediaSlide": {
      "imageCornerRadius": "8px",
      "captionStyle": "italic",
      "imageMaxWidth": "70%"
    },
    "bibliographySlide": {
      "fontSize": "0.7em",
      "columns": 2
    }
  },

  "transitions": {
    "slide": "slide",
    "speed": "default"
  },

  "reveal": {
    "width": 1920,
    "height": 1080,
    "margin": 0.04,
    "center": true,
    "hash": true,
    "progress": true,
    "controls": true
  }
}
```

### Available Themes
| Theme ID          | Style                                  |
|-------------------|----------------------------------------|
| `minimal-classic` | White bg, serif headings, clean        |
| `modern-dark`     | Dark bg, neon accents, sans-serif      |
| `modern-light`    | Light bg, vibrant palette, rounded     |
| `corporate`       | Navy/gray, structured, logo-ready      |
| `academic`        | Cream bg, small fonts, citation-heavy  |

---

## 5) Layout Engine (`app/planner/layout_engine.py`)

```python
"""Rule-based layout assignment for slides."""


LAYOUT_RULES = {
    "title": {
        "max_bullets": 0,
        "requires_visual": False,
        "css_class": "slide-title",
    },
    "content": {
        "max_bullets": 5,
        "requires_visual": False,
        "css_class": "slide-content",
    },
    "two_column": {
        "max_bullets": 8,
        "requires_visual": False,
        "css_class": "slide-two-col",
    },
    "media": {
        "max_bullets": 3,
        "requires_visual": True,
        "css_class": "slide-media",
    },
    "timeline": {
        "max_bullets": 0,
        "requires_visual": False,
        "css_class": "slide-timeline",
    },
    "bibliography": {
        "max_bullets": 20,
        "requires_visual": False,
        "css_class": "slide-bibliography",
    },
}


def get_layout(slide_type: str) -> dict:
    return LAYOUT_RULES.get(slide_type, LAYOUT_RULES["content"])
```
