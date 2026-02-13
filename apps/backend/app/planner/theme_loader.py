"""Theme loader — reads and validates theme JSON files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import structlog

logger = structlog.get_logger()

THEMES_DIR = Path(__file__).resolve().parents[4] / "shared" / "themes"


def list_themes() -> list[dict[str, str]]:
    """List available theme IDs and names."""
    themes = []
    for f in sorted(THEMES_DIR.glob("*.json")):
        try:
            data = json.loads(f.read_text())
            themes.append({"id": data.get("id", f.stem), "name": data.get("name", f.stem)})
        except Exception:
            logger.warning("theme_load_failed", file=str(f))
    return themes


def load_theme(theme_id: str) -> dict[str, Any]:
    """Load a theme by ID. Falls back to minimal-classic."""
    theme_path = THEMES_DIR / f"{theme_id}.json"
    if not theme_path.exists():
        logger.warning("theme_not_found", theme_id=theme_id, fallback="minimal-classic")
        theme_path = THEMES_DIR / "minimal-classic.json"

    return json.loads(theme_path.read_text(encoding="utf-8"))
