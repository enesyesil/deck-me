"""Unit tests for visual slot assignment in layout engine."""

from app.models.research import ProviderInfo, ResearchSection, ResearchSnapshot
from app.planner.layout_engine import assign_layout


def _snapshot_with_sections(sections: list[ResearchSection]) -> ResearchSnapshot:
    return ResearchSnapshot(
        title="Global Energy Transition",
        summary="Energy markets are shifting toward renewables.",
        provider=ProviderInfo(id="openai", model="gpt-4o"),
        request={"topic": "Global Energy Transition"},
        sections=sections,
        citations=[],
    )


def test_layout_engine_adds_fallback_visual_slot_when_section_has_none():
    snapshot = _snapshot_with_sections(
        [
            ResearchSection(
                heading="Policy Shifts",
                summaryBullets=["Governments expanded clean-energy incentives."],
                claims=[],
                keyDates=[],
                visualSuggestions=[],
            )
        ]
    )

    plan = assign_layout(snapshot, visual_density="high")
    content_slide = next(slide for slide in plan.slides if slide.type != "title")

    assert len(content_slide.visual_slots) == 1
    assert content_slide.visual_slots[0].query


def test_layout_engine_respects_visual_density_none():
    snapshot = _snapshot_with_sections(
        [
            ResearchSection(
                heading="Technology Costs",
                summaryBullets=["Solar and storage costs continued to decline."],
                claims=[],
                keyDates=[],
                visualSuggestions=[],
            )
        ]
    )

    plan = assign_layout(snapshot, visual_density="none")
    content_slide = next(slide for slide in plan.slides if slide.type != "title")

    assert content_slide.visual_slots == []
