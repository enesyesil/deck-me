"""Wikimedia Commons media search service."""

from __future__ import annotations

import structlog
import httpx

from app.config import get_settings
from app.models.media import MediaAsset
from app.utils.ids import generate_id

logger = structlog.get_logger()

COMMONS_API = "https://commons.wikimedia.org/w/api.php"


class MediaSearchService:
    """Search Wikimedia Commons for freely-licensed images."""

    async def search(self, query: str, *, limit: int = 5) -> list[MediaAsset]:
        """Search Wikimedia Commons for images matching the query."""
        settings = get_settings()

        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": "6",  # File namespace
            "gsrlimit": str(limit),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": "800",
        }

        try:
            async with httpx.AsyncClient(
                headers={"User-Agent": settings.wikimedia_user_agent},
                timeout=15.0,
            ) as client:
                resp = await client.get(COMMONS_API, params=params)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as e:
            logger.error("wikimedia_search_error", query=query, error=str(e))
            return []

        pages = data.get("query", {}).get("pages", {})
        assets: list[MediaAsset] = []

        for page in pages.values():
            ii = page.get("imageinfo", [{}])[0]
            if not ii:
                continue

            ext = ii.get("extmetadata", {})

            # Extract license info
            license_name = ext.get("LicenseShortName", {}).get("value", "Unknown")
            license_url = ext.get("LicenseUrl", {}).get("value", "")
            author = ext.get("Artist", {}).get("value", "Unknown")
            # Strip HTML from author
            import re
            author = re.sub(r"<[^>]+>", "", author).strip()

            source_url = ii.get("url", "")
            thumb_url = ii.get("thumburl", source_url)
            page_url = ii.get("descriptionurl", "")

            attribution = f"© {author} — {license_name}"
            if page_url:
                attribution += f" — {page_url}"

            assets.append(MediaAsset(
                title=page.get("title", "").replace("File:", ""),
                source_url=source_url,
                thumb_url=thumb_url,
                page_url=page_url,
                width=ii.get("width", 0),
                height=ii.get("height", 0),
                mime_type=ii.get("mime", "image/jpeg"),
                license_name=license_name,
                license_url=license_url,
                requires_attribution=True,
                attribution_text=attribution,
                author=author,
            ))

        logger.info("wikimedia_search", query=query, results=len(assets))
        return assets
