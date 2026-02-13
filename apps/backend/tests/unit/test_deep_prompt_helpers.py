"""Unit tests for deep research query and section-target helpers."""

from app.services.deep_research_service import (
    _build_focus_terms,
    _derive_section_targets,
    _extract_core_question,
    _filter_queries_by_focus,
    _focus_relevance_score,
    _normalize_visual_query,
    _sanitize_query,
    _topic_query_seed,
)


def test_topic_query_seed_strips_prompt_labels_and_core_question_noise():
    topic = (
        "Research Prompt: The Destruction of the Khwarezmian Empire\n"
        "\n"
        "Core Question:\n"
        "How did this event change the Islamic world?"
    )

    seed = _topic_query_seed(topic)

    assert seed == "The Destruction of the Khwarezmian Empire"


def test_sanitize_query_collapses_whitespace_and_truncates():
    raw = "  This    is   a   very long query " + ("word " * 80)
    sanitized = _sanitize_query(raw)

    assert "  " not in sanitized
    assert len(sanitized) <= 180


def test_derive_section_targets_scales_with_findings():
    low = _derive_section_targets(
        {"output_prefs": {"max_sections": 8}},
        findings_count=5,
        iteration_count=1,
    )
    high = _derive_section_targets(
        {"output_prefs": {"max_sections": 8}},
        findings_count=80,
        iteration_count=3,
    )

    assert low[2] < high[2]
    assert high[2] <= 18


def test_normalize_visual_query_removes_noise():
    normalized = _normalize_visual_query(
        "Research Prompt:  Mongol invasion of Baghdad??",
        heading="Baghdad",
    )

    assert "Research Prompt" not in normalized
    assert "?" not in normalized
    assert normalized == "Mongol invasion of Baghdad"


def test_extract_core_question_prefers_core_question_block():
    topic = (
        "Research Prompt: Topic title\n"
        "Core Question:\n"
        "How did this transformation change institutions over time?"
    )
    core = _extract_core_question(topic)
    assert core == "How did this transformation change institutions over time?"


def test_focus_relevance_score_distinguishes_relevant_from_tangential_text():
    focus_terms = _build_focus_terms(
        "The destruction of the Khwarezmian Empire and changes in the Islamic world"
    )
    relevant = _focus_relevance_score(
        (
            "Khwarezmian collapse reshaped political and intellectual "
            "institutions in the Islamic world."
        ),
        focus_terms,
    )
    tangential = _focus_relevance_score(
        "A modern mobile app user growth story in North America.",
        focus_terms,
    )
    assert relevant > tangential


def test_filter_queries_by_focus_recenters_off_topic_queries():
    kept, rewritten = _filter_queries_by_focus(
        [
            "Mongol invasion of Khwarezm consequences",
            "best coffee machine 2026",
        ],
        focus_terms=["mongol", "khwarezm", "islamic"],
        topic_seed="Mongol destruction of Khwarezmian Empire",
    )

    assert any("Mongol invasion of Khwarezm consequences" in query for query in kept)
    assert any("Mongol destruction of Khwarezmian Empire" in query for query in kept)
    assert rewritten >= 1
