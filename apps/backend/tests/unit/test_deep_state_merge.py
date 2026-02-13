"""Unit tests for deep research state merge helpers."""

from app.services.deep_research_service import _merge_unique_queries


def test_merge_unique_queries_preserves_order_and_uniqueness():
    existing = ["AI trends", "AI regulation"]
    incoming = ["ai trends", "AI in healthcare", "  ", "AI regulation", "AI safety"]

    merged = _merge_unique_queries(existing, incoming)

    assert merged == ["AI trends", "AI regulation", "AI in healthcare", "AI safety"]


def test_merge_unique_queries_applies_max_size():
    existing = [f"q{i}" for i in range(5)]
    incoming = [f"x{i}" for i in range(10)]

    merged = _merge_unique_queries(existing, incoming, max_size=8)

    assert len(merged) == 8
    assert merged[:5] == existing
