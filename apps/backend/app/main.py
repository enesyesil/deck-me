"""Deck-Me Backend — FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db.engine import init_db, close_db
from app.providers.registry import init_providers
from app.routes import health, research, decks, media, export
from app.routes import settings as settings_routes
from app.utils.paths import ensure_data_dirs
from app.ws.progress import progress_manager

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    """Startup / shutdown lifecycle."""
    settings = get_settings()
    ensure_data_dirs()
    await init_db()
    init_providers()
    logger.info(
        "server_starting",
        env=settings.deck_me_env,
        data_dir=str(settings.data_dir),
    )
    yield
    await close_db()
    logger.info("server_stopping")


def create_app() -> FastAPI:
    """Build the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title="Deck-Me API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.is_development else None,
        redoc_url=None,
    )

    # CORS
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "tauri://localhost",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount routes
    api = "/api/v1"
    application.include_router(health.router, prefix=api)
    application.include_router(research.router, prefix=api)
    application.include_router(decks.router, prefix=api)
    application.include_router(media.router, prefix=api)
    application.include_router(export.router, prefix=api)
    application.include_router(settings_routes.router, prefix=api)

    # WebSocket endpoint
    @application.websocket("/ws/progress")
    async def ws_progress(ws: WebSocket) -> None:
        await progress_manager.connect(ws)
        try:
            while True:
                await ws.receive_text()  # keep alive
        except WebSocketDisconnect:
            progress_manager.disconnect(ws)

    return application


# Application instance for uvicorn
app = create_app()
