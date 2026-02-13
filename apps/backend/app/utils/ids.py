"""Prefixed ULID generator for canonical entity IDs."""

from __future__ import annotations

from ulid import ULID

PREFIX_MAP: dict[str, str] = {
    "research_run": "rr",
    "research_snapshot": "rs",
    "slide_plan": "sp",
    "slide": "sl",
    "visual_slot": "vs",
    "deck": "dk",
    "media_asset": "ma",
    "media_cache": "mc",
    "citation": "ct",
}


def generate_id(entity_type: str) -> str:
    """Generate a prefixed ULID like ``rr_01J3...``."""
    prefix = PREFIX_MAP.get(entity_type)
    if prefix is None:
        raise ValueError(
            f"Unknown entity type '{entity_type}'. "
            f"Valid types: {', '.join(sorted(PREFIX_MAP))}"
        )
    return f"{prefix}_{ULID()}"
