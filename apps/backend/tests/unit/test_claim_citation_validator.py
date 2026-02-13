"""Unit tests for deep claim/citation validator."""

from app.models.research import Citation, Claim, ProviderInfo, ResearchSection, ResearchSnapshot
from app.services.deep_research_service import validate_snapshot_claim_citations


def _snapshot_with_claims(
    *claims: Claim,
    citation_url: str = "https://example.com",
) -> ResearchSnapshot:
    section = ResearchSection(
        heading="Section",
        summaryBullets=["Bullet 1", "Bullet 2", "Bullet 3"],
        claims=list(claims),
        keyDates=[],
        visualSuggestions=[],
    )
    return ResearchSnapshot(
        title="Title",
        summary="Summary",
        provider=ProviderInfo(id="openai", model="gpt-4o"),
        request={"topic": "AI"},
        sections=[section],
        citations=[
            Citation(
                url=citation_url,
                title="Example Source",
                publisher="Example Publisher",
                author="Example Author",
                snippet="Snippet",
            )
        ],
    )


def test_validator_allows_claim_with_valid_https_citation():
    snapshot = _snapshot_with_claims(Claim(text="Fact", citationIds=[0]))
    warnings = validate_snapshot_claim_citations(snapshot)
    assert warnings == []


def test_validator_flags_missing_citation_ids():
    snapshot = _snapshot_with_claims(Claim(text="Fact without citation"))
    warnings = validate_snapshot_claim_citations(snapshot)
    assert any("missing citation" in warning.lower() for warning in warnings)


def test_validator_flags_non_http_citation_urls():
    snapshot = _snapshot_with_claims(
        Claim(text="Fact", citationIds=[0]),
        citation_url="ftp://example.com",
    )
    warnings = validate_snapshot_claim_citations(snapshot)
    assert any("without valid http/https urls" in warning.lower() for warning in warnings)


def test_validator_flags_out_of_range_citation_indexes():
    snapshot = _snapshot_with_claims(Claim(text="Fact", citationIds=[99]))
    warnings = validate_snapshot_claim_citations(snapshot)
    assert any("missing citation indexes" in warning.lower() for warning in warnings)
