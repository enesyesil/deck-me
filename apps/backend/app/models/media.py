"""Media asset models — Pydantic v2."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.utils.ids import generate_id


class MediaAsset(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("media_asset"))
    title: str
    source_url: str
    thumb_url: str = ""
    page_url: str
    width: int = 0
    height: int = 0
    mime_type: str = "image/jpeg"

    # License
    license_name: str
    license_url: str = ""
    requires_attribution: bool = True
    attribution_text: str

    # Provenance
    author: str = "Unknown"

    # Local (set after download)
    local_path: str | None = None
