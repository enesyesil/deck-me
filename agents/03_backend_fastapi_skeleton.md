# 03 — Backend FastAPI Skeleton

> Implementation guide for the FastAPI backend service.  
> Covers app factory, routing, middleware, dependency injection, config, and every endpoint.

---

## 1) Directory Structure

```
apps/backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app factory + lifespan
│   ├── config.py            # pydantic-settings (env + defaults)
│   ├── dependencies.py      # FastAPI Depends() factories
│   │
│   ├── routes/
│   │   ├── __init__.py      # router aggregation
│   │   ├── health.py        # GET /api/v1/health
│   │   ├── research.py      # POST + GET /api/v1/research
│   │   ├── decks.py         # POST + GET /api/v1/decks
│   │   ├── media.py         # GET /api/v1/media/search
│   │   └── export.py        # POST /api/v1/decks/:id/export
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── common.py        # ApiResponse, ApiError, envelope helpers
│   │   ├── research.py      # ResearchRunRequest, ResearchRun, ResearchSnapshot, etc.
│   │   ├── deck.py          # DeckCreateRequest, SlidePlan, Slide, DeckArtifact
│   │   └── media.py         # MediaAsset, VisualSuggestion, VisualSlot
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── research_service.py
│   │   ├── deck_service.py
│   │   ├── media_service.py
│   │   └── export_service.py
│   │
│   ├── providers/           # (see agent 04)
│   ├── normalizers/         # (see agent 05)
│   ├── planner/             # (see agent 06)
│   ├── renderer/            # (see agent 08)
│   ├── export/              # (see agent 09)
│   ├── db/                  # (see agent 03_storage)
│   ├── ws/
│   │   ├── __init__.py
│   │   └── progress.py      # WebSocket progress manager
│   └── utils/
│       ├── __init__.py
│       ├── ids.py            # ULID generation with prefixes
│       ├── paths.py          # DATA_DIR path builders
│       └── secrets.py        # macOS Keychain wrapper
│
├── prompts/                  # Prompt template files
├── tests/
├── pyproject.toml
├── alembic.ini
└── Dockerfile
```

---

## 2) App Factory (`app/main.py`)

```python
"""FastAPI application factory for Deck-Me backend."""

from contextlib import asynccontextmanager
import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db.engine import init_db, close_db
from app.providers.registry import init_providers
from app.routes import health, research, decks, media, export
from app.ws.progress import progress_manager

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    settings = get_settings()
    logger.info("starting", env=settings.env, data_dir=str(settings.data_dir))

    # Initialize database (run migrations, create tables)
    await init_db(settings)

    # Initialize provider registry
    await init_providers(settings)

    # Ensure data directories exist
    settings.ensure_dirs()

    yield

    # Cleanup
    await close_db()
    logger.info("shutdown_complete")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Deck-Me API",
        description="AI research & presentation engine",
        version="0.1.0",
        docs_url="/docs" if settings.env == "development" else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    # CORS — only allow desktop app origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "tauri://localhost",
            "http://localhost:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount routes
    prefix = "/api/v1"
    app.include_router(health.router, prefix=prefix, tags=["health"])
    app.include_router(research.router, prefix=prefix, tags=["research"])
    app.include_router(decks.router, prefix=prefix, tags=["decks"])
    app.include_router(media.router, prefix=prefix, tags=["media"])
    app.include_router(export.router, prefix=prefix, tags=["export"])

    # WebSocket
    app.include_router(progress_manager.router)

    return app


app = create_app()
```

---

## 3) Configuration (`app/config.py`)

```python
"""Application settings via pydantic-settings."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="",
        case_sensitive=False,
    )

    # App
    deck_me_env: str = "development"
    data_dir: Path = Path("./data")

    # Server
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    backend_log_level: str = "info"

    # Research defaults
    default_provider: str = "openai"
    default_depth: str = "standard"
    default_max_sections: int = 8

    # Media
    wikimedia_user_agent: str = "DeckMe/0.1.0 (https://github.com/<org>/deck-me)"
    media_cache_days: int = 7

    @property
    def env(self) -> str:
        return self.deck_me_env

    @property
    def db_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.data_dir}/deck-me.db"

    def ensure_dirs(self) -> None:
        """Create all required data directories."""
        for subdir in ["research", "decks", "media", "exports", "logs"]:
            (self.data_dir / subdir).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

---

## 4) API Response Envelope (`app/models/common.py`)

```python
"""Standard API response models."""

from typing import Any, Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class ApiError(BaseModel):
    code: str              # e.g., "PROVIDER_ERROR", "VALIDATION_ERROR"
    message: str           # human-readable error message
    details: dict[str, Any] | None = None


class ApiResponse(BaseModel, Generic[T]):
    ok: bool
    data: T | None = None
    error: ApiError | None = None
    warnings: list[str] = []


# Helper constructors
def success(data: Any, warnings: list[str] | None = None) -> dict:
    return {"ok": True, "data": data, "warnings": warnings or []}


def error(code: str, message: str, details: dict | None = None) -> dict:
    return {"ok": False, "error": {"code": code, "message": message, "details": details}}
```

---

## 5) Route Implementations

### 5.1 Health (`app/routes/health.py`)
```python
from fastapi import APIRouter

router = APIRouter()

@router.get("/health")
async def health_check():
    return {
        "ok": True,
        "data": {
            "status": "healthy",
            "version": "0.1.0",
        }
    }
```

### 5.2 Research (`app/routes/research.py`)
```python
from fastapi import APIRouter, BackgroundTasks, Depends
from app.models.research import ResearchRunRequest
from app.models.common import success, error
from app.services.research_service import ResearchService
from app.dependencies import get_research_service

router = APIRouter()

@router.post("/research")
async def start_research(
    request: ResearchRunRequest,
    background_tasks: BackgroundTasks,
    service: ResearchService = Depends(get_research_service),
):
    """Start a new research run. Returns immediately with a run ID.
    Progress updates are sent via WebSocket /ws/progress."""
    try:
        run = await service.create_run(request)
        background_tasks.add_task(service.execute_run, run.id)
        return success({"id": run.id, "status": run.status})
    except Exception as e:
        return error("RESEARCH_START_FAILED", str(e))

@router.get("/research/{run_id}")
async def get_research(
    run_id: str,
    service: ResearchService = Depends(get_research_service),
):
    """Get research run status and result."""
    run = await service.get_run(run_id)
    if not run:
        return error("NOT_FOUND", f"Research run {run_id} not found")
    return success(run.model_dump())

@router.get("/research/{run_id}/snapshot")
async def get_snapshot(
    run_id: str,
    service: ResearchService = Depends(get_research_service),
):
    """Get the completed research snapshot."""
    snapshot = await service.get_snapshot_by_run(run_id)
    if not snapshot:
        return error("NOT_FOUND", "Snapshot not found or research not complete")
    return success(snapshot.model_dump())
```

### 5.3 Decks (`app/routes/decks.py`)
```python
from fastapi import APIRouter, BackgroundTasks, Depends
from app.models.deck import DeckCreateRequest
from app.models.common import success, error
from app.services.deck_service import DeckService
from app.dependencies import get_deck_service

router = APIRouter()

@router.post("/decks")
async def create_deck(
    request: DeckCreateRequest,
    background_tasks: BackgroundTasks,
    service: DeckService = Depends(get_deck_service),
):
    """Create a new deck from a research snapshot."""
    try:
        deck = await service.create_deck(request)
        background_tasks.add_task(service.plan_and_render, deck.id)
        return success({"id": deck.id, "status": deck.status})
    except Exception as e:
        return error("DECK_CREATE_FAILED", str(e))

@router.get("/decks")
async def list_decks(
    limit: int = 20,
    offset: int = 0,
    service: DeckService = Depends(get_deck_service),
):
    """List all decks, newest first."""
    decks = await service.list_decks(limit=limit, offset=offset)
    return success(decks)

@router.get("/decks/{deck_id}")
async def get_deck(
    deck_id: str,
    service: DeckService = Depends(get_deck_service),
):
    """Get deck details including slide plan."""
    deck = await service.get_deck(deck_id)
    if not deck:
        return error("NOT_FOUND", f"Deck {deck_id} not found")
    return success(deck.model_dump())

@router.post("/decks/{deck_id}/render")
async def render_deck(
    deck_id: str,
    service: DeckService = Depends(get_deck_service),
):
    """Re-render a deck to HTML."""
    try:
        result = await service.render(deck_id)
        return success(result)
    except Exception as e:
        return error("RENDER_FAILED", str(e))
```

### 5.4 Media (`app/routes/media.py`)
```python
from fastapi import APIRouter, Depends, Query
from app.services.media_service import MediaService
from app.models.common import success, error
from app.dependencies import get_media_service

router = APIRouter()

@router.get("/media/search")
async def search_media(
    q: str = Query(..., min_length=2, description="Search query"),
    limit: int = Query(5, ge=1, le=20),
    service: MediaService = Depends(get_media_service),
):
    """Search Wikimedia Commons for images."""
    try:
        results = await service.search(q, limit=limit)
        return success(results)
    except Exception as e:
        return error("MEDIA_SEARCH_FAILED", str(e))
```

### 5.5 Export (`app/routes/export.py`)
```python
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from app.services.export_service import ExportService
from app.models.common import success, error
from app.dependencies import get_export_service

router = APIRouter()

@router.post("/decks/{deck_id}/export")
async def export_deck(
    deck_id: str,
    format: str = "pdf",
    include_notes: bool = False,
    service: ExportService = Depends(get_export_service),
):
    """Export a deck to PDF."""
    try:
        export_path = await service.export(deck_id, format=format, include_notes=include_notes)
        return success({"path": str(export_path), "format": format})
    except Exception as e:
        return error("EXPORT_FAILED", str(e))

@router.get("/exports/{deck_id}/download")
async def download_export(
    deck_id: str,
    service: ExportService = Depends(get_export_service),
):
    """Download an exported PDF."""
    path = await service.get_export_path(deck_id)
    if not path or not path.exists():
        return error("NOT_FOUND", "Export not found")
    return FileResponse(path, media_type="application/pdf", filename=f"deck-{deck_id}.pdf")
```

---

## 6) Dependency Injection (`app/dependencies.py`)

```python
"""FastAPI dependency injection factories."""

from functools import lru_cache
from app.config import get_settings
from app.db.engine import get_session
from app.db.repository import Repository
from app.services.research_service import ResearchService
from app.services.deck_service import DeckService
from app.services.media_service import MediaService
from app.services.export_service import ExportService
from app.providers.registry import get_registry


async def get_repository():
    async with get_session() as session:
        yield Repository(session)


async def get_research_service():
    settings = get_settings()
    registry = get_registry()
    async with get_session() as session:
        repo = Repository(session)
        yield ResearchService(repo=repo, registry=registry, settings=settings)


async def get_deck_service():
    settings = get_settings()
    async with get_session() as session:
        repo = Repository(session)
        yield DeckService(repo=repo, settings=settings)


async def get_media_service():
    settings = get_settings()
    yield MediaService(settings=settings)


async def get_export_service():
    settings = get_settings()
    yield ExportService(settings=settings)
```

---

## 7) WebSocket Progress Manager (`app/ws/progress.py`)

```python
"""WebSocket manager for real-time progress updates."""

import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import structlog

logger = structlog.get_logger()

router = APIRouter()


class ProgressManager:
    def __init__(self):
        self._connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self._connections.append(ws)
        logger.info("ws_connected", total=len(self._connections))

    async def disconnect(self, ws: WebSocket):
        self._connections.remove(ws)
        logger.info("ws_disconnected", total=len(self._connections))

    async def broadcast(self, message: dict):
        """Send progress update to all connected clients."""
        dead = []
        for ws in self._connections:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.remove(ws)

    async def send_progress(
        self,
        type: str,         # "research_progress" | "render_progress"
        id: str,           # run/deck ID
        progress: float,   # 0.0–1.0
        stage: str,        # current stage name
        message: str,      # human-readable status
    ):
        await self.broadcast({
            "type": type,
            "id": id,
            "progress": progress,
            "stage": stage,
            "message": message,
        })


progress_manager = ProgressManager()


@router.websocket("/ws/progress")
async def ws_progress(websocket: WebSocket):
    await progress_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive; client doesn't send data
            await websocket.receive_text()
    except WebSocketDisconnect:
        await progress_manager.disconnect(websocket)
```

---

## 8) Utility Modules

### ULID ID Generator (`app/utils/ids.py`)
```python
"""Prefixed ULID generation for all entity types."""

from ulid import ULID

_PREFIXES = {
    "research_run": "rr",
    "research_snapshot": "rs",
    "deck": "dk",
    "slide_plan": "sp",
    "slide": "sl",
    "media_asset": "ma",
    "citation": "c",
    "visual_slot": "vs",
}

def generate_id(entity_type: str) -> str:
    prefix = _PREFIXES.get(entity_type)
    if not prefix:
        raise ValueError(f"Unknown entity type: {entity_type}")
    return f"{prefix}_{ULID()}"
```

### Path Helpers (`app/utils/paths.py`)
```python
"""DATA_DIR path builders."""

from pathlib import Path
from app.config import get_settings

def research_dir(snapshot_id: str) -> Path:
    return get_settings().data_dir / "research" / snapshot_id

def deck_dir(deck_id: str) -> Path:
    return get_settings().data_dir / "decks" / deck_id

def media_path(asset_id: str, ext: str) -> Path:
    return get_settings().data_dir / "media" / f"{asset_id}.{ext}"

def export_path(deck_id: str, format: str = "pdf") -> Path:
    return get_settings().data_dir / "exports" / deck_id / f"deck.{format}"
```

### Secrets Manager (`app/utils/secrets.py`)
```python
"""macOS Keychain wrapper for API key storage."""

import keyring

SERVICE = "deck-me"

def get_api_key(provider: str) -> str | None:
    return keyring.get_password(SERVICE, f"{provider}_api_key")

def set_api_key(provider: str, key: str) -> None:
    keyring.set_password(SERVICE, f"{provider}_api_key", key)

def delete_api_key(provider: str) -> None:
    keyring.delete_password(SERVICE, f"{provider}_api_key")
```

---

## 9) Structured Logging

```python
# In main.py or config.py
import structlog

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
    logger_factory=structlog.PrintLoggerFactory(),
)
```

Every log entry includes: `timestamp`, `level`, `event`, plus context fields like `research_id`, `deck_id`, `duration_ms`.

**Never log**: API keys, raw prompts (may contain user data), full LLM responses (too large).

---

## 10) Error Handling Pattern

```python
# In each service method:
from app.models.common import error

class ResearchService:
    async def execute_run(self, run_id: str):
        try:
            # ... business logic ...
            pass
        except ProviderError as e:
            # Known provider failures (rate limit, auth, etc.)
            await self._update_run_error(run_id, "PROVIDER_ERROR", str(e), recoverable=True)
        except NormalizationError as e:
            # Malformed LLM output
            await self._update_run_error(run_id, "NORMALIZATION_ERROR", str(e), recoverable=False)
        except Exception as e:
            # Unexpected failures
            logger.exception("unexpected_error", run_id=run_id)
            await self._update_run_error(run_id, "INTERNAL_ERROR", "Unexpected error", recoverable=False)
```

---

## 11) Dockerfile

```dockerfile
FROM python:3.11-slim AS base

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir -e .

# Install Playwright Chromium (for PDF export)
RUN playwright install chromium --with-deps

# Copy source
COPY app/ app/
COPY prompts/ prompts/
COPY alembic.ini .

# Create data directory
RUN mkdir -p /data

ENV DECK_ME_ENV=production
ENV DATA_DIR=/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```
