"""Layout engine — assigns slide types and layouts to research sections."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.models.deck import Slide, SlidePlan, VisualSlot

if TYPE_CHECKING:
    from app.models.research import ResearchSection, ResearchSnapshot


def assign_layout(
    snapshot: ResearchSnapshot,
    *,
    theme_id: str = "minimal-classic",
    max_slides: int = 30,
    max_words_per_slide: int = 45,
    visual_density: str = "high",
) -> SlidePlan:
    """Build a SlidePlan from a ResearchSnapshot using rule-based assignment."""
    slides: list[Slide] = []
    order = 0

    # 1. Title slide
    slides.append(Slide(
        type="title",
        title=snapshot.title,
        bullets=[snapshot.summary] if snapshot.summary else [],
        order=order,
    ))
    order += 1

    # 2. Content slides from sections
    for section in snapshot.sections:
        if order >= max_slides - 1:  # Reserve last for bibliography
            break

        # Decide slide type based on section content
        has_visuals = bool(section.visual_suggestions)
        has_dates = bool(section.key_dates)
        bullets_count = len(section.summary_bullets)

        if has_dates and len(section.key_dates) >= 3:
            slide_type = "timeline"
        elif has_visuals and visual_density in ("high", "medium") and bullets_count <= 3:
            slide_type = "media"
        elif bullets_count > 4:
            slide_type = "two_column"
        else:
            slide_type = "content"

        # Build visual slots
        visual_slots = []
        if visual_density != "none":
            slot_limit = 2 if slide_type == "media" else 1
            for vs in section.visual_suggestions:
                query = (vs.query or "").strip()
                if not query:
                    continue
                visual_slots.append(
                    VisualSlot(
                        query=query,
                        placement=vs.placement_hint,
                    )
                )
                if len(visual_slots) >= slot_limit:
                    break

            # Enforce at least one visual slot per non-title section.
            if not visual_slots:
                visual_slots.append(
                    VisualSlot(
                        query=_fallback_visual_query(snapshot.title, section),
                        placement="support",
                    )
                )

        # Truncate bullets to max_words_per_slide
        truncated_bullets = _truncate_bullets(
            section.summary_bullets, max_words_per_slide
        )

        slides.append(Slide(
            type=slide_type,
            title=section.heading,
            bullets=truncated_bullets,
            speaker_notes=_build_speaker_notes(section),
            visual_slots=visual_slots,
            order=order,
        ))
        order += 1

    # 3. Bibliography slide
    if snapshot.citations:
        bib_bullets = [
            f"[{i+1}] {c.title or c.url}" for i, c in enumerate(snapshot.citations[:15])
        ]
        slides.append(Slide(
            type="bibliography",
            title="References",
            bullets=bib_bullets,
            order=order,
        ))

    return SlidePlan(
        snapshot_id=snapshot.id,
        theme_id=theme_id,
        max_slides=max_slides,
        max_words_per_slide=max_words_per_slide,
        visual_density=visual_density,
        slides=slides,
    )


def _truncate_bullets(bullets: list[str], max_words: int) -> list[str]:
    """Truncate each bullet to roughly max_words per slide total."""
    if not bullets:
        return bullets
    per_bullet = max(max_words // len(bullets), 10)
    result = []
    for b in bullets:
        words = b.split()
        if len(words) > per_bullet:
            result.append(" ".join(words[:per_bullet]) + "…")
        else:
            result.append(b)
    return result


def _build_speaker_notes(section: ResearchSection) -> str:
    """Generate speaker notes from claims and dates."""
    notes: list[str] = []
    for claim in section.claims[:3]:
        notes.append(f"• {claim.text}")
    for date in section.key_dates[:3]:
        notes.append(f"📅 {date}")
    return "\n".join(notes)


def _fallback_visual_query(snapshot_title: str, section: ResearchSection) -> str:
    """Create a topic-anchored fallback query when LLM visual suggestions are missing."""
    heading = " ".join(section.heading.split())
    topic = " ".join(snapshot_title.split())
    combined = f"{heading} {topic}".strip()
    if len(combined) > 90:
        combined = heading
    if not combined:
        combined = topic
    return combined or "historical event photo"
