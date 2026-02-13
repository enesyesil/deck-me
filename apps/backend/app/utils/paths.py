"""Path helpers — all data paths relative to DATA_DIR."""

from __future__ import annotations

from pathlib import Path

from app.config import get_settings


def _data_dir() -> Path:
    return get_settings().data_dir


def research_dir(snapshot_id: str) -> Path:
    """``data/research/<snapshot_id>/``"""
    return _data_dir() / "research" / snapshot_id


def media_path(asset_id: str, ext: str = "jpg") -> Path:
    """``data/media/<asset_id>.<ext>``"""
    return _data_dir() / "media" / f"{asset_id}.{ext}"


def deck_dir(plan_id: str) -> Path:
    """``data/decks/<plan_id>/``"""
    return _data_dir() / "decks" / plan_id


def export_path(deck_id: str, fmt: str = "pdf") -> Path:
    """``data/exports/<deck_id>/deck.<fmt>``"""
    return _data_dir() / "exports" / deck_id / f"deck.{fmt}"

def ensure_data_dirs() -> None:
    """Create base data directories if they don't exist."""
    base = _data_dir()
    for sub in ("research", "media", "decks", "exports"):
        (base / sub).mkdir(parents=True, exist_ok=True)
