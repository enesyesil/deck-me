"""Media routes — search Wikimedia Commons."""

from __future__ import annotations

from fastapi import APIRouter

from app.models.common import success
from app.services.media_service import MediaSearchService

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/search")
async def search_media(q: str = "", limit: int = 5) -> dict:  # type: ignore[type-arg]
    """Search Wikimedia Commons for images."""
    if not q:
        return success([])

    service = MediaSearchService()
    assets = await service.search(q, limit=limit)

    results = [
        {
            "id": a.id,
            "title": a.title,
            "thumb_url": a.thumb_url,
            "page_url": a.page_url,
            "width": a.width,
            "height": a.height,
            "license": a.license_name,
            "attribution": a.attribution_text,
        }
        for a in assets
    ]

    return success(results)
