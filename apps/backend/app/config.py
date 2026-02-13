"""Configuration — pydantic-settings driven."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ─── Environment ────────────────────────────────
    deck_me_env: str = "development"

    # ─── Paths ──────────────────────────────────────
    data_dir: Path = Path("data")

    # ─── Server ─────────────────────────────────────
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    # ─── Research Defaults ──────────────────────────
    default_provider: str = "openai"
    default_depth: str = "standard"

    # ─── Media ──────────────────────────────────────
    wikimedia_user_agent: str = (
        "DeckMe/0.1.0 (https://github.com/deck-me; contact@example.com) httpx/0.27"
    )
    media_cache_days: int = 7

    @property
    def is_development(self) -> bool:
        return self.deck_me_env == "development"

    @property
    def db_url(self) -> str:
        db_path = self.data_dir / "deck-me.db"
        return f"sqlite+aiosqlite:///{db_path}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
