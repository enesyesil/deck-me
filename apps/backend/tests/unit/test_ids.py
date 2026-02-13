"""Tests for ULID generation."""

from app.utils.ids import generate_id
import pytest


def test_generate_id_has_prefix():
    id = generate_id("research_run")
    assert id.startswith("rr_")


def test_generate_id_deck_prefix():
    id = generate_id("deck")
    assert id.startswith("dk_")


def test_generate_id_is_unique():
    ids = {generate_id("deck") for _ in range(100)}
    assert len(ids) == 100


def test_generate_id_rejects_unknown_type():
    with pytest.raises(ValueError, match="Unknown entity type"):
        generate_id("unknown_type")
