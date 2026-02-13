# 07 — Media Pipeline (Wikimedia Commons)

> Implementation guide for searching, downloading, caching, and attributing media assets  
> from Wikimedia Commons. No other media source is supported in v1.

---

## 1) Architecture

```
VisualSlot.query                          visual_suggestions from slides
      │                                            │
      ▼                                            ▼
┌─────────────────────────────────────────────────────┐
│                  MediaService                       │
│                                                     │
│  ┌──────────┐    ┌──────────────┐    ┌───────────┐  │
│  │ Search   │ →  │ Filter &     │ →  │ Download  │  │
│  │ (API)    │    │ Rank         │    │ & Cache   │  │
│  └──────────┘    └──────────────┘    └───────────┘  │
│                                                     │
│  ┌──────────────┐    ┌─────────────────────┐        │
│  │ Attribution  │    │ Cache Check          │        │
│  │ Builder      │    │ (DB: media_cache)    │        │
│  └──────────────┘    └─────────────────────┘        │
└─────────────────────────────────────────────────────┘
      │
      ▼
MediaAsset (canonical model) → stored in DB + filesystem
```

---

## 2) Service Implementation (`app/services/media_service.py`)

```python
"""Media service — Wikimedia Commons search, download, and caching."""

import httpx
import structlog
from pathlib import Path
from datetime import datetime, timezone

from app.config import get_settings
from app.models.media import MediaAsset
from app.db.models import MediaCacheRow
from app.utils.ids import generate_id
from app.utils.paths import media_path

logger = structlog.get_logger()

# Wikimedia API constants
WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"
MAX_CONCURRENT_DOWNLOADS = 3


class MediaService:
    """Search Wikimedia Commons and manage media assets."""

    def __init__(self, settings=None):
        self._settings = settings or get_settings()
        self._user_agent = self._settings.wikimedia_user_agent
        self._cache_days = self._settings.media_cache_days

    async def search(self, query: str, limit: int = 5) -> list[MediaAsset]:
        """
        Search Wikimedia Commons for images.

        Args:
            query: Search string (e.g., "Berlin Wall 1989 photograph")
            limit: Max results to return (1-20)

        Returns:
            List of MediaAsset objects with URLs and metadata.
        """
        # Step 1: Check cache
        cached = await self._check_cache(query)
        if cached:
            logger.info("media_cache_hit", query=query, results=len(cached))
            return cached

        # Step 2: Query Wikimedia API
        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap|drawing {query}",
            "gsrnamespace": 6,           # File namespace
            "gsrlimit": limit * 2,       # over-fetch for filtering
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": 1920,          # request thumbnail at 1920px width
        }

        async with httpx.AsyncClient(
            timeout=15.0,
            headers={"User-Agent": self._user_agent},
        ) as client:
            try:
                response = await client.get(WIKIMEDIA_API, params=params)
                response.raise_for_status()
                data = response.json()
            except httpx.HTTPError as e:
                logger.error("wikimedia_api_error", query=query, error=str(e))
                return []

        # Step 3: Parse results
        pages = data.get("query", {}).get("pages", {})
        assets = []

        for page_id, page in pages.items():
            if int(page_id) < 0:
                continue  # invalid page

            imageinfo = page.get("imageinfo", [{}])[0]
            extmeta = imageinfo.get("extmetadata", {})

            # Skip non-images
            mime = imageinfo.get("mime", "")
            if not mime.startswith("image/"):
                continue

            # Extract license
            license_name = extmeta.get("License", {}).get("value", "Unknown")
            license_url = extmeta.get("LicenseUrl", {}).get("value", "")

            # Skip non-free images
            if not self._is_free_license(license_name):
                continue

            asset = MediaAsset(
                title=page.get("title", "").replace("File:", ""),
                source_url=imageinfo.get("url", ""),
                thumb_url=imageinfo.get("thumburl", imageinfo.get("url", "")),
                page_url=f"https://commons.wikimedia.org/wiki/{page.get('title', '')}",
                width=imageinfo.get("width", 0),
                height=imageinfo.get("height", 0),
                mime_type=mime,
                license_name=license_name,
                license_url=license_url,
                requires_attribution=True,
                attribution_text=self._build_attribution(extmeta, page.get("title", "")),
                author=extmeta.get("Artist", {}).get("value", "Unknown"),
            )
            assets.append(asset)

        # Sort by image quality (prefer larger images)
        assets.sort(key=lambda a: a.width * a.height, reverse=True)
        assets = assets[:limit]

        logger.info("wikimedia_search", query=query, results=len(assets))
        return assets

    async def download_and_cache(self, asset: MediaAsset) -> str:
        """
        Download a media asset and save to local filesystem.

        Returns:
            Local file path (relative to DATA_DIR).
        """
        # Determine extension
        ext_map = {"image/jpeg": "jpg", "image/png": "png", "image/svg+xml": "svg", "image/webp": "webp"}
        ext = ext_map.get(asset.mime_type, "jpg")

        local_path = media_path(asset.id, ext)
        local_path.parent.mkdir(parents=True, exist_ok=True)

        # Download
        async with httpx.AsyncClient(
            timeout=30.0,
            headers={"User-Agent": self._user_agent},
        ) as client:
            response = await client.get(asset.thumb_url or asset.source_url)
            response.raise_for_status()
            local_path.write_bytes(response.content)

        logger.info("media_downloaded", asset_id=asset.id, path=str(local_path), size=len(response.content))
        return str(local_path.relative_to(self._settings.data_dir))

    async def resolve_visual_slots(self, visual_slots: list[dict]) -> list[dict]:
        """
        Resolve all visual slots in a slide plan.
        Searches Wikimedia and downloads the best result for each slot.
        """
        resolved = []
        for slot in visual_slots:
            query = slot.get("query", "")
            if not query:
                resolved.append(slot)
                continue

            results = await self.search(query, limit=1)
            if results:
                asset = results[0]
                local_path = await self.download_and_cache(asset)
                slot["resolved_asset_id"] = asset.id
                slot["resolved_url"] = asset.source_url
                slot["resolved_local_path"] = local_path
                slot["attribution"] = asset.attribution_text

            resolved.append(slot)

        return resolved

    # ─── Private Helpers ──────────────────────────────

    def _is_free_license(self, license_name: str) -> bool:
        """Check if license allows free use with attribution."""
        free_licenses = [
            "cc-by", "cc-by-sa", "cc0", "pd", "public domain",
            "gfdl", "free art license",
        ]
        license_lower = license_name.lower()
        return any(fl in license_lower for fl in free_licenses)

    def _build_attribution(self, extmeta: dict, title: str) -> str:
        """Build proper attribution string for Wikimedia media."""
        author = extmeta.get("Artist", {}).get("value", "Unknown")
        license_name = extmeta.get("License", {}).get("value", "")
        # Strip HTML tags from author
        import re
        author_clean = re.sub(r'<[^>]+>', '', author).strip()

        return f'"{title.replace("File:", "")}" by {author_clean}, {license_name}, via Wikimedia Commons'

    async def _check_cache(self, query: str) -> list[MediaAsset] | None:
        """Check if we have cached results for this query."""
        # Implementation: query media_cache table
        # If found and not expired (< cache_days old), return cached assets
        # Otherwise return None
        return None  # TODO: implement with repository
```

---

## 3) Media Asset Model (`app/models/media.py`)

```python
"""Media asset models — Pydantic v2."""

from pydantic import BaseModel, Field
from app.utils.ids import generate_id


class MediaAsset(BaseModel):
    id: str = Field(default_factory=lambda: generate_id("media_asset"))
    title: str
    source_url: str                      # original full-res URL on Wikimedia
    thumb_url: str = ""                  # resized thumbnail URL
    page_url: str                        # Wikimedia page URL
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
    local_path: str | None = None        # relative to DATA_DIR


class VisualSuggestion(BaseModel):
    """Visual suggestion from research — NOT the same as MediaAsset."""
    type: str                            # image | map | timeline | chart
    query: str                           # search query
    preferred_source: str = "wikimedia"
    why_this_visual: str
    placement_hint: str = "support"      # hero | support | background
```

---

## 4) Wikimedia API Reference

### Search endpoint
```
GET https://commons.wikimedia.org/w/api.php
  ?action=query
  &format=json
  &generator=search
  &gsrsearch=filetype:bitmap|drawing <query>
  &gsrnamespace=6
  &gsrlimit=10
  &prop=imageinfo
  &iiprop=url|size|mime|extmetadata
  &iiurlwidth=1920
```

### Rate Limiting
- **Polite policy**: Max 200 requests/second, but we use max 5/second
- **User-Agent required**: Must include app name + contact info
- **No authentication needed** for search

### Wikimedia User-Agent Format
```
DeckMe/0.1.0 (https://github.com/<org>/deck-me; contact@example.com) httpx/0.27
```

---

## 5) Caching Strategy

| What            | TTL             | Where                    |
|-----------------|-----------------|--------------------------|
| Search results  | 7 days          | `media_cache` DB table   |
| Downloaded files| Indefinite      | `data/media/<id>.ext`    |
| Cache eviction  | On user request | `make clear-media-cache` |

### Cache check flow:
1. Hash query → check DB for recent matching row
2. If found AND file still exists on disk → return cached
3. If found BUT file missing → re-download, update row
4. If not found → search API, download, insert row

---

## 6) Attribution Requirements

Every media file used in a deck MUST include proper attribution:

```html
<!-- In rendered HTML, bibliography slide or footer -->
<div class="attribution">
  <small>
    "Berlin Wall 1989" by Roger Wollstadt, CC BY-SA 2.0, via Wikimedia Commons
  </small>
</div>
```

Attribution is stored in `MediaAsset.attribution_text` and rendered by the Reveal.js templates.
