"""PDF export service using Playwright."""

from __future__ import annotations

import asyncio
import sys
import structlog
from pathlib import Path

from app.config import get_settings
from app.db.repository import Repository
from app.utils.paths import export_path

logger = structlog.get_logger()


class ExportService:
    """Export rendered decks to PDF using Playwright."""

    def __init__(self, repo: Repository) -> None:
        self._repo = repo

    async def export_to_pdf(self, deck_id: str) -> Path | None:
        """Export a deck's HTML preview to PDF."""
        deck = await self._repo.get_deck(deck_id)
        if not deck or not deck.preview_html_path:
            logger.error("export_no_deck", deck_id=deck_id)
            return None

        settings = get_settings()
        html_path = settings.data_dir / deck.preview_html_path
        if not html_path.exists():
            logger.error("export_no_html", path=str(html_path))
            return None

        pdf_out = export_path(deck_id, "pdf")
        pdf_out.parent.mkdir(parents=True, exist_ok=True)

        try:
            await self._render_pdf(html_path, pdf_out)

            # Update deck in DB
            deck.exported_pdf_path = f"exports/{deck_id}/deck.pdf"
            deck.error_json = None
            await self._repo.update_deck(deck)

            logger.info("pdf_exported", deck_id=deck_id, path=str(pdf_out))
            return pdf_out

        except Exception as e:
            message = str(e)
            missing_browser = (
                "Executable doesn't exist" in message and "chromium" in message.lower()
            )

            if missing_browser:
                logger.warning("playwright_chromium_missing", deck_id=deck_id)
                installed, install_detail = await self._install_chromium()
                if installed:
                    try:
                        await self._render_pdf(html_path, pdf_out)
                        deck.exported_pdf_path = f"exports/{deck_id}/deck.pdf"
                        deck.error_json = None
                        await self._repo.update_deck(deck)
                        logger.info("pdf_exported_after_browser_install", deck_id=deck_id, path=str(pdf_out))
                        return pdf_out
                    except Exception as retry_error:
                        message = f"PDF export failed after installing Chromium: {retry_error}"
                else:
                    detail = install_detail or "Unknown install error"
                    message = (
                        "Playwright Chromium is missing and auto-install failed. "
                        "Run `python -m playwright install chromium` in backend environment. "
                        f"Details: {detail}"
                    )

            logger.error("pdf_export_failed", deck_id=deck_id, error=message)
            deck.error_json = {"code": "EXPORT_FAILED", "message": message}
            await self._repo.update_deck(deck)
            return None

    async def _render_pdf(self, html_path: Path, pdf_out: Path) -> None:
        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()

            file_url = f"file://{html_path.resolve()}?print-pdf"
            await page.goto(file_url, wait_until="networkidle", timeout=30_000)

            try:
                await page.wait_for_function(
                    "window.Reveal && window.Reveal.isReady && window.Reveal.isReady()",
                    timeout=12_000,
                )
            except Exception:
                await page.wait_for_timeout(2_000)

            await page.pdf(
                path=str(pdf_out),
                width="1920px",
                height="1080px",
                print_background=True,
                prefer_css_page_size=True,
            )
            await browser.close()

    async def _install_chromium(self) -> tuple[bool, str]:
        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "playwright",
                "install",
                "chromium",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=300)
            except TimeoutError:
                proc.kill()
                await proc.communicate()
                return False, "Timed out while installing Playwright Chromium"

            if proc.returncode == 0:
                return True, ""

            detail = (stderr or stdout or b"").decode("utf-8", errors="ignore").strip()
            return False, detail[:600]
        except Exception as exc:
            return False, str(exc)
