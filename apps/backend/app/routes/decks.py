"""Deck routes — create decks, get status, serve previews."""

from __future__ import annotations

import json
from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.engine import get_session
from app.db.repository import Repository
from app.models.common import success, error
from app.models.deck import DeckCreateRequest
from app.services.deck_service import DeckService

router = APIRouter(prefix="/decks", tags=["decks"])


def _get_service(session: AsyncSession = Depends(get_session)) -> DeckService:
    return DeckService(repo=Repository(session))


@router.get("")
async def list_decks(
    session: AsyncSession = Depends(get_session),
) -> dict:  # type: ignore[type-arg]
    """List all created decks."""
    repo = Repository(session)
    rows = await repo.list_decks()
    return success([
        {
            "id": row.id,
            "status": row.status,
            "plan_id": row.plan_id,
            "snapshot_id": row.snapshot_id,
            "preview_html_path": row.preview_html_path,
            "created_at": str(row.created_at),
        }
        for row in rows
    ])


@router.post("")
async def create_deck(
    request: DeckCreateRequest,
    service: DeckService = Depends(_get_service),
) -> dict:  # type: ignore[type-arg]
    """Create a deck from a research snapshot."""
    try:
        deck = await service.create_deck(request)
        return success({
            "id": deck.id,
            "plan_id": deck.plan_id,
            "status": deck.status,
            "preview_html_path": deck.preview_html_path,
        })
    except ValueError as e:
        return error("INVALID", str(e))
    except Exception as e:
        return error("INTERNAL", str(e))


@router.get("/{deck_id}")
async def get_deck(
    deck_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:  # type: ignore[type-arg]
    """Get deck status."""
    repo = Repository(session)
    deck = await repo.get_deck(deck_id)
    if not deck:
        return error("NOT_FOUND", f"Deck '{deck_id}' not found")
    return success({
        "id": deck.id,
        "status": deck.status,
        "plan_id": deck.plan_id,
        "snapshot_id": deck.snapshot_id,
        "preview_html_path": deck.preview_html_path,
        "exported_pdf_path": deck.exported_pdf_path,
        "created_at": str(deck.created_at),
    })


@router.get("/{deck_id}/preview")
async def preview_deck(
    deck_id: str,
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    """Serve the rendered HTML preview."""
    repo = Repository(session)
    deck = await repo.get_deck(deck_id)
    if not deck or not deck.preview_html_path:
        return HTMLResponse("<h1>Deck not found</h1>", status_code=404)

    html_path = get_settings().data_dir / deck.preview_html_path
    if not html_path.exists():
        return HTMLResponse("<h1>Preview not generated</h1>", status_code=404)

    return HTMLResponse(html_path.read_text(encoding="utf-8"))
