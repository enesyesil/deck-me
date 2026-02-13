"""FastAPI dependency injection factories."""

from __future__ import annotations

from app.config import Settings, get_settings


def get_app_settings() -> Settings:
    """Provide Settings as a FastAPI dependency."""
    return get_settings()
