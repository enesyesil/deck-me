"""Export routes — PDF export for decks."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.engine import get_session
from app.db.repository import Repository
from app.export.pdf_exporter import ExportService
from app.models.common import success, error

router = APIRouter(prefix="/export", tags=["export"])


@router.post("/decks/{deck_id}")
async def export_deck(
    deck_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:  # type: ignore[type-arg]
    """Export a deck to PDF."""
    repo = Repository(session)
    service = ExportService(repo=repo)
    pdf_path = await service.export_to_pdf(deck_id)

    if pdf_path is None:
        detail = f"Could not export deck '{deck_id}'"
        deck = await repo.get_deck(deck_id)
        if deck and isinstance(deck.error_json, dict):
            maybe = deck.error_json.get("message")
            if isinstance(maybe, str) and maybe.strip():
                detail = maybe
        return error("EXPORT_FAILED", detail)

    return success({
        "deck_id": deck_id,
        "format": "pdf",
        "path": str(pdf_path),
    })


@router.get("/decks/{deck_id}/download")
async def download_deck(
    deck_id: str,
    session: AsyncSession = Depends(get_session),
) -> FileResponse:
    """Download the exported PDF."""
    repo = Repository(session)
    deck = await repo.get_deck(deck_id)
    if not deck or not deck.exported_pdf_path:
        raise HTTPException(status_code=404, detail="Exported PDF not found")

    from app.config import get_settings
    pdf_path = get_settings().data_dir / deck.exported_pdf_path
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Exported PDF file missing on disk")

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"deck-{deck_id}.pdf",
    )
