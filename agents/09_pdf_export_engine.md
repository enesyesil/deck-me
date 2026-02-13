# 09 — PDF Export Engine

> Implementation guide for exporting Reveal.js HTML decks to PDF using Playwright.  
> Single-page PDF with one slide per page, maintaining aspect ratio.

---

## 1) Architecture

```
preview.html (on disk)
       │
       ▼
┌─────────────────────┐
│  Playwright          │   Headless Chromium
│  (async, headless)   │   Loads HTML → prints to PDF
└─────────────────────┘
       │
       ▼
   deck.pdf (saved to data/exports/<dk_id>/deck.pdf)
```

---

## 2) Implementation (`app/export/pdf_exporter.py`)

```python
"""PDF export via Playwright — renders Reveal.js HTML to PDF."""

import structlog
from pathlib import Path
from playwright.async_api import async_playwright

from app.config import get_settings
from app.utils.paths import deck_dir, export_path

logger = structlog.get_logger()


class PDFExporter:
    """Export a rendered Reveal.js deck to PDF."""

    def __init__(self):
        self._settings = get_settings()

    async def export(
        self,
        deck_id: str,
        plan_id: str,
        include_notes: bool = False,
        width: int = 1920,
        height: int = 1080,
    ) -> Path:
        """
        Export a deck to PDF.

        Args:
            deck_id: Deck artifact ID
            plan_id: Slide plan ID (used to find preview.html)
            include_notes: If True, append speaker notes below each slide
            width: PDF page width in pixels
            height: PDF page height in pixels

        Returns:
            Path to the generated PDF file

        Raises:
            FileNotFoundError: If preview.html doesn't exist
            RuntimeError: If Playwright fails
        """
        # Locate the HTML file
        html_path = deck_dir(plan_id) / "preview.html"
        if not html_path.exists():
            raise FileNotFoundError(f"Preview HTML not found: {html_path}")

        # Prepare output path
        pdf_path = export_path(deck_id, "pdf")
        pdf_path.parent.mkdir(parents=True, exist_ok=True)

        # Build the file URL with print-pdf query parameter
        # Reveal.js ?print-pdf mode lays out all slides vertically for printing
        file_url = f"file://{html_path.resolve()}?print-pdf"
        if include_notes:
            file_url += "&showNotes=separate-page"

        logger.info("pdf_export_starting", deck_id=deck_id, html=str(html_path))

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()

            # Set viewport to slide dimensions
            await page.set_viewport_size({"width": width, "height": height})

            # Navigate and wait for Reveal.js to initialize
            await page.goto(file_url, wait_until="networkidle")

            # Wait for Reveal.js to be ready
            await page.wait_for_function(
                "() => typeof Reveal !== 'undefined' && Reveal.isReady()",
                timeout=15000,
            )

            # Additional wait for fonts and images
            await page.wait_for_timeout(1000)

            # Generate PDF
            await page.pdf(
                path=str(pdf_path),
                width=f"{width}px",
                height=f"{height}px",
                print_background=True,
                prefer_css_page_size=True,
                margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
            )

            await browser.close()

        file_size = pdf_path.stat().st_size
        logger.info(
            "pdf_export_complete",
            deck_id=deck_id,
            path=str(pdf_path),
            size_bytes=file_size,
        )

        return pdf_path
```

---

## 3) Export Service (`app/services/export_service.py`)

```python
"""Export service — orchestrates PDF generation."""

import structlog
from pathlib import Path

from app.export.pdf_exporter import PDFExporter
from app.config import get_settings
from app.utils.paths import export_path

logger = structlog.get_logger()


class ExportService:

    def __init__(self, settings=None):
        self._settings = settings or get_settings()
        self._exporter = PDFExporter()

    async def export(
        self,
        deck_id: str,
        plan_id: str | None = None,
        format: str = "pdf",
        include_notes: bool = False,
    ) -> Path:
        """
        Export a deck.

        Args:
            deck_id: Deck artifact ID
            plan_id: Slide plan ID (if not provided, look up from DB)
            format: Export format (only "pdf" supported in v1)
            include_notes: Include speaker notes in export

        Returns:
            Path to exported file
        """
        if format != "pdf":
            raise ValueError(f"Unsupported export format: {format}. Only 'pdf' is supported.")

        # TODO: look up plan_id from deck record if not provided
        if not plan_id:
            raise ValueError("plan_id is required")

        return await self._exporter.export(
            deck_id=deck_id,
            plan_id=plan_id,
            include_notes=include_notes,
        )

    async def get_export_path(self, deck_id: str) -> Path | None:
        """Get the path to an existing export."""
        path = export_path(deck_id, "pdf")
        return path if path.exists() else None
```

---

## 4) Reveal.js Print-PDF Mode

Reveal.js has a built-in print mode activated by `?print-pdf` query parameter:

- Lays out all slides vertically in a single scroll
- Each slide becomes one "page" for PDF printing
- Backgrounds, transitions, and animations are flattened
- Speaker notes can be shown on separate pages with `&showNotes=separate-page`

### Requirements for print-pdf to work:
1. The `print-pdf` plugin must be included (bundled in Reveal.js 5.x)
2. CSS `@page` rules should match slide dimensions
3. All media must be loaded before printing (hence `networkidle`)

---

## 5) PDF Quality Settings

| Setting                    | Value         | Why                                   |
|----------------------------|---------------|---------------------------------------|
| Resolution                 | 1920×1080     | Standard HD aspect ratio              |
| Print background           | `true`        | Include slide backgrounds/colors      |
| Prefer CSS page size       | `true`        | Let Reveal.js control layout          |
| Margins                    | All `0`       | Edge-to-edge slides                   |
| Wait for network idle      | Yes           | Ensure all images loaded              |
| Additional wait            | 1000ms        | Buffer for fonts and rendering        |
| Reveal.js ready check      | Yes           | Ensure initialization complete        |

---

## 6) Error Handling

| Error                           | Response                            |
|---------------------------------|-------------------------------------|
| preview.html not found          | `FileNotFoundError` → 404 to user  |
| Playwright not installed        | Clear error: "Run `playwright install chromium`" |
| Chromium launch failed          | `RuntimeError` → 500 with hint     |
| Timeout waiting for Reveal.js   | Retry once, then fail              |
| PDF generation failed           | `RuntimeError` → 500               |

---

## 7) Testing

```python
# tests/integration/test_export_pipeline.py
import pytest
from pathlib import Path
from app.export.pdf_exporter import PDFExporter

@pytest.mark.integration
@pytest.mark.asyncio
async def test_pdf_export(tmp_path):
    # Create a minimal Reveal.js HTML file
    html = '''
    <!DOCTYPE html>
    <html><head>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/reveal.js@5.1.0/dist/reveal.css">
    </head><body>
    <div class="reveal"><div class="slides">
    <section><h1>Test</h1></section>
    </div></div>
    <script src="https://cdn.jsdelivr.net/npm/reveal.js@5.1.0/dist/reveal.js"></script>
    <script>Reveal.initialize();</script>
    </body></html>
    '''
    html_path = tmp_path / "preview.html"
    html_path.write_text(html)

    exporter = PDFExporter()
    pdf_path = tmp_path / "output.pdf"

    # Note: This test requires Playwright chromium to be installed
    # Run: playwright install chromium
    result = await exporter.export("dk_test", str(tmp_path))
    assert result.exists()
    assert result.stat().st_size > 0
```

---

## 8) Future Formats

| Format | Status   | Technology                       |
|--------|----------|----------------------------------|
| PDF    | ✅ v1    | Playwright headless Chromium     |
| PPTX   | 🔮 v2   | `python-pptx` library           |
| PNG    | 🔮 v2   | Playwright screenshot per slide  |
| HTML   | ✅ v1    | Already generated (preview.html) |
