"""Unit tests for deck media query simplification and asset ranking."""

from app.models.media import MediaAsset
from app.services.deck_service import (
    _candidate_media_queries,
    _extract_entity_phrases,
    _media_asset_score,
    _query_keywords,
    _select_best_media_asset,
    _simplify_media_query,
)


def _asset(
    *,
    title: str,
    width: int,
    height: int,
    mime_type: str = "image/jpeg",
) -> MediaAsset:
    return MediaAsset(
        title=title,
        source_url=f"https://example.com/{title}.jpg",
        thumb_url=f"https://example.com/{title}-thumb.jpg",
        page_url=f"https://commons.wikimedia.org/wiki/{title}",
        width=width,
        height=height,
        mime_type=mime_type,
        license_name="CC BY-SA",
        attribution_text="Attribution",
        author="Author",
    )


def test_simplify_media_query_truncates_long_queries():
    query = "This is an extremely long query " * 10
    simplified = _simplify_media_query(query)

    assert len(simplified.split()) <= 10


def test_select_best_media_asset_prefers_high_resolution_photo_over_logo():
    logo = _asset(title="Project logo", width=512, height=512, mime_type="image/png")
    photo = _asset(title="Historic city panorama", width=2200, height=1200, mime_type="image/jpeg")

    best = _select_best_media_asset([logo, photo])

    assert best is not None
    assert best.title == "Historic city panorama"


def test_select_best_media_asset_prefers_query_relevant_asset():
    unrelated = _asset(title="Landscape painting in museum", width=2400, height=1350)
    related = _asset(title="Renewable energy wind farm offshore", width=1800, height=1100)

    best = _select_best_media_asset(
        [unrelated, related],
        query_terms=_query_keywords("renewable energy offshore wind farm"),
    )

    assert best is not None
    assert best.title == "Renewable energy wind farm offshore"


def test_candidate_media_queries_include_slide_and_topic_fallbacks():
    candidates = _candidate_media_queries(
        "EU battery production 2025 capacity",
        slide_title="Battery Manufacturing",
        topic_title="European EV Supply Chain",
    )

    assert candidates
    assert any("Battery Manufacturing" in c for c in candidates)
    assert any("European EV Supply Chain" in c for c in candidates)


def test_candidate_media_queries_broad_mode_adds_entity_backstops():
    candidates = _candidate_media_queries(
        "Otrar 1218",
        slide_title="The Execution of Mongol Traders at Otrar (1218)",
        topic_title="The Destruction of the Khwarezmian Empire",
        bullets=[
            "Genghis Khan used this event as a pretext for invasion.",
            "The Khwarezmian state failed diplomatic de-escalation.",
        ],
        broad=True,
    )

    assert any("Genghis Khan" in c for c in candidates)
    assert any("map" in c.lower() for c in candidates)
    assert any("portrait" in c.lower() for c in candidates)


def test_candidate_media_queries_broad_mode_is_topic_agnostic():
    candidates = _candidate_media_queries(
        "Battery recycling Europe 2025",
        slide_title="Battery Recycling Capacity by Region",
        topic_title="European EV Supply Chain",
        bullets=[
            "Battery recycling plants expanded rapidly across EU markets.",
            "Supply-chain resilience improved with domestic processing.",
        ],
        broad=True,
    )

    lowered = [c.lower() for c in candidates]
    assert any("battery recycling" in c for c in lowered)
    assert any("european ev supply chain" in c for c in lowered)
    assert all("mongol" not in c for c in lowered)
    assert all("khwar" not in c for c in lowered)


def test_extract_entity_phrases_prefers_named_entities():
    phrases = _extract_entity_phrases(
        "Shah Muhammad II's Diplomatic Breach",
        "Genghis Khan launched the invasion after Otrar.",
    )

    assert any("Shah Muhammad II" in p for p in phrases)
    assert any("Genghis Khan" in p for p in phrases)


def test_media_asset_score_prefers_context_overlap_over_concept_only_match():
    concept_only = _asset(
        title="European EV supply chain resilience roadmap",
        width=1800,
        height=1050,
    )
    context_rich = _asset(
        title="Battery recycling capacity by region Europe 2025",
        width=1700,
        height=1000,
    )

    topic_terms = _query_keywords("european ev supply chain")
    concept_terms = _query_keywords("supply chain resilience industrial strategy")
    context_terms = _query_keywords("battery recycling capacity region europe 2025")
    query_terms = _query_keywords("battery recycling capacity region europe")

    concept_score = _media_asset_score(
        concept_only,
        query_terms=query_terms,
        topic_terms=topic_terms,
        concept_terms=concept_terms,
        context_terms=context_terms,
    )
    context_score = _media_asset_score(
        context_rich,
        query_terms=query_terms,
        topic_terms=topic_terms,
        concept_terms=concept_terms,
        context_terms=context_terms,
    )

    assert context_score > concept_score


def test_media_asset_score_prefers_year_alignment_for_date_sensitive_queries():
    with_year = _asset(
        title="Siege of Otrar 1218",
        width=1600,
        height=900,
    )
    without_year = _asset(
        title="Siege of Otrar",
        width=1600,
        height=900,
    )

    year_terms = {"1218"}
    query_terms = _query_keywords("siege Otrar 1218")
    topic_terms = _query_keywords("Khwarezmian Empire")

    score_with_year = _media_asset_score(
        with_year,
        query_terms=query_terms,
        topic_terms=topic_terms,
        year_terms=year_terms,
    )
    score_without_year = _media_asset_score(
        without_year,
        query_terms=query_terms,
        topic_terms=topic_terms,
        year_terms=year_terms,
    )

    assert score_with_year > score_without_year


def test_media_asset_score_penalizes_logo_even_with_term_overlap():
    logo = _asset(
        title="Battery Recycling Europe logo",
        width=1700,
        height=1000,
        mime_type="image/png",
    )
    photo = _asset(
        title="Battery recycling facility in Europe",
        width=1700,
        height=1000,
        mime_type="image/jpeg",
    )

    query_terms = _query_keywords("battery recycling europe")

    logo_score = _media_asset_score(logo, query_terms=query_terms)
    photo_score = _media_asset_score(photo, query_terms=query_terms)

    assert photo_score > logo_score
