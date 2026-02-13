"""Unit tests for deep critic routing decisions."""

from app.services.deep_research_service import _should_continue_loop


def test_should_continue_when_below_threshold_and_budget_remaining():
    assert _should_continue_loop(
        quality_score=0.72,
        iteration=2,
        max_iterations=4,
        quality_threshold=0.8,
    )


def test_should_not_continue_when_threshold_met():
    assert not _should_continue_loop(
        quality_score=0.8,
        iteration=2,
        max_iterations=4,
        quality_threshold=0.8,
    )


def test_should_not_continue_when_iteration_budget_exhausted():
    assert not _should_continue_loop(
        quality_score=0.2,
        iteration=4,
        max_iterations=4,
        quality_threshold=0.8,
    )
