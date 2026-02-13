# 03 — Storage: SQLite + Filesystem

> Implementation guide for the storage layer: SQLAlchemy ORM, Alembic migrations,  
> repository pattern, and filesystem layout for artifacts.

---

## 1) Database Configuration

### Connection
```python
# app/db/engine.py
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.config import get_settings

_engine = None
_session_factory = None


async def init_db(settings=None):
    global _engine, _session_factory
    settings = settings or get_settings()

    _engine = create_async_engine(
        settings.db_url,
        echo=(settings.env == "development"),
        pool_pre_ping=True,
    )
    _session_factory = async_sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    # Create tables (for development; production uses Alembic)
    if settings.env == "development":
        from app.db.models import Base
        async with _engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)


async def close_db():
    global _engine
    if _engine:
        await _engine.dispose()


async def get_session():
    """Async context manager for database sessions."""
    async with _session_factory() as session:
        yield session
```

### DB URL
- Development: `sqlite+aiosqlite:///./data/deck-me.db`
- Production: `sqlite+aiosqlite:///~/.deck-me/data/deck-me.db`
- Tests: `sqlite+aiosqlite:///:memory:`

---

## 2) SQLAlchemy ORM Models (`app/db/models.py`)

```python
"""SQLAlchemy ORM models — maps to SQLite tables."""

from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Text, Integer, Float, Boolean, DateTime, JSON, ForeignKey
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class ResearchRunRow(Base):
    __tablename__ = "research_runs"

    id = Column(String(30), primary_key=True)          # rr_<ulid>
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    status = Column(String(20), nullable=False, default="queued")
        # queued | running | done | error | cancelled
    request_json = Column(JSON, nullable=False)         # full ResearchRunRequest
    provider_id = Column(String(20), nullable=False)    # openai | anthropic | google
    model = Column(String(50), nullable=False)

    # Progress tracking
    progress_stage = Column(String(30), default="starting")
    progress_percent = Column(Float, default=0.0)
    progress_message = Column(String(255), default="")

    # Result (set on completion)
    snapshot_id = Column(String(30), ForeignKey("research_snapshots.id"), nullable=True)

    # Error (set on failure)
    error_code = Column(String(50), nullable=True)
    error_message = Column(Text, nullable=True)
    error_recoverable = Column(Boolean, nullable=True)

    # Metrics
    duration_ms = Column(Integer, nullable=True)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    estimated_cost_usd = Column(Float, nullable=True)

    # Relationships
    snapshot = relationship("ResearchSnapshotRow", back_populates="run")


class ResearchSnapshotRow(Base):
    __tablename__ = "research_snapshots"

    id = Column(String(30), primary_key=True)           # rs_<ulid>
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    title = Column(String(255), nullable=False)
    provider_id = Column(String(20), nullable=False)
    model = Column(String(50), nullable=False)

    # Content paths (relative to DATA_DIR)
    report_markdown_path = Column(String(255), nullable=True)
        # e.g. "research/rs_xxx/report.md"
    snapshot_json_path = Column(String(255), nullable=True)
        # e.g. "research/rs_xxx/snapshot.json"
    raw_trace_path = Column(String(255), nullable=True)
        # e.g. "research/rs_xxx/raw_trace.json"

    # Structured data (stored inline for fast queries)
    sections_json = Column(JSON, nullable=False, default=[])
    citations_json = Column(JSON, nullable=False, default=[])
    warnings = Column(JSON, nullable=False, default=[])
    request_json = Column(JSON, nullable=False)

    # Relationships
    run = relationship("ResearchRunRow", back_populates="snapshot")
    decks = relationship("DeckArtifactRow", back_populates="snapshot")


class CitationRow(Base):
    __tablename__ = "citations"

    id = Column(String(30), primary_key=True)           # c_<ulid>
    snapshot_id = Column(String(30), ForeignKey("research_snapshots.id"), nullable=False)
    url = Column(Text, nullable=False)
    title = Column(String(255), nullable=False)
    publisher = Column(String(255), nullable=False)
    author = Column(String(255), nullable=True)
    published_at = Column(DateTime, nullable=True)
    accessed_at = Column(DateTime, nullable=False)
    snippet = Column(String(250), nullable=True)


class SlidePlanRow(Base):
    __tablename__ = "slide_plans"

    id = Column(String(30), primary_key=True)           # sp_<ulid>
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    snapshot_id = Column(String(30), ForeignKey("research_snapshots.id"), nullable=False)
    theme_id = Column(String(50), nullable=False, default="minimal-classic")

    # Constraints used during planning
    max_slides = Column(Integer, default=20)
    max_words_per_slide = Column(Integer, default=45)
    visual_density = Column(String(10), default="high")

    # Full slide plan (stored as JSON for flexibility)
    slides_json = Column(JSON, nullable=False, default=[])

    # Relationships
    deck = relationship("DeckArtifactRow", back_populates="plan", uselist=False)


class DeckArtifactRow(Base):
    __tablename__ = "deck_artifacts"

    id = Column(String(30), primary_key=True)           # dk_<ulid>
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    plan_id = Column(String(30), ForeignKey("slide_plans.id"), nullable=False)
    snapshot_id = Column(String(30), ForeignKey("research_snapshots.id"), nullable=False)
    status = Column(String(20), nullable=False, default="pending")
        # pending | generating | generated | exporting | error

    # Output paths (relative to DATA_DIR)
    preview_html_path = Column(String(255), nullable=True)
        # e.g. "decks/dk_xxx/preview.html"
    exported_pdf_path = Column(String(255), nullable=True)
        # e.g. "exports/dk_xxx/deck.pdf"

    # Media used
    media_assets_json = Column(JSON, nullable=False, default=[])
    warnings = Column(JSON, nullable=False, default=[])

    # Error
    error_code = Column(String(50), nullable=True)
    error_message = Column(Text, nullable=True)

    # Relationships
    plan = relationship("SlidePlanRow", back_populates="deck")
    snapshot = relationship("ResearchSnapshotRow", back_populates="decks")


class MediaCacheRow(Base):
    __tablename__ = "media_cache"

    id = Column(String(30), primary_key=True)           # ma_<ulid>
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    query = Column(String(255), nullable=False, index=True)
    source_url = Column(Text, nullable=False)
    page_url = Column(Text, nullable=False)
    local_path = Column(String(255), nullable=False)    # relative to DATA_DIR
    mime_type = Column(String(50), nullable=False)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)

    # License
    license_name = Column(String(100), nullable=False)
    license_url = Column(Text, nullable=True)
    requires_attribution = Column(Boolean, nullable=False, default=True)
    attribution_text = Column(Text, nullable=False)
    title = Column(String(255), nullable=False)
    author = Column(String(255), nullable=True)
```

---

## 3) Repository Pattern (`app/db/repository.py`)

```python
"""CRUD operations for all entities."""

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import (
    ResearchRunRow, ResearchSnapshotRow, CitationRow,
    SlidePlanRow, DeckArtifactRow, MediaCacheRow,
)


class Repository:
    def __init__(self, session: AsyncSession):
        self.session = session

    # ─── Research Runs ────────────────────

    async def create_research_run(self, run: ResearchRunRow) -> ResearchRunRow:
        self.session.add(run)
        await self.session.commit()
        await self.session.refresh(run)
        return run

    async def get_research_run(self, run_id: str) -> ResearchRunRow | None:
        result = await self.session.execute(
            select(ResearchRunRow).where(ResearchRunRow.id == run_id)
        )
        return result.scalar_one_or_none()

    async def update_research_run(self, run_id: str, **kwargs) -> None:
        run = await self.get_research_run(run_id)
        if run:
            for key, value in kwargs.items():
                setattr(run, key, value)
            await self.session.commit()

    # ─── Research Snapshots ───────────────

    async def create_snapshot(self, snapshot: ResearchSnapshotRow) -> ResearchSnapshotRow:
        self.session.add(snapshot)
        await self.session.commit()
        await self.session.refresh(snapshot)
        return snapshot

    async def get_snapshot(self, snapshot_id: str) -> ResearchSnapshotRow | None:
        result = await self.session.execute(
            select(ResearchSnapshotRow).where(ResearchSnapshotRow.id == snapshot_id)
        )
        return result.scalar_one_or_none()

    # ─── Decks ────────────────────────────

    async def create_deck(self, deck: DeckArtifactRow) -> DeckArtifactRow:
        self.session.add(deck)
        await self.session.commit()
        await self.session.refresh(deck)
        return deck

    async def get_deck(self, deck_id: str) -> DeckArtifactRow | None:
        result = await self.session.execute(
            select(DeckArtifactRow).where(DeckArtifactRow.id == deck_id)
        )
        return result.scalar_one_or_none()

    async def list_decks(self, limit: int = 20, offset: int = 0) -> list[DeckArtifactRow]:
        result = await self.session.execute(
            select(DeckArtifactRow)
            .order_by(desc(DeckArtifactRow.created_at))
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update_deck(self, deck_id: str, **kwargs) -> None:
        deck = await self.get_deck(deck_id)
        if deck:
            for key, value in kwargs.items():
                setattr(deck, key, value)
            await self.session.commit()

    # ─── Slide Plans ─────────────────────

    async def create_slide_plan(self, plan: SlidePlanRow) -> SlidePlanRow:
        self.session.add(plan)
        await self.session.commit()
        await self.session.refresh(plan)
        return plan

    # ─── Media Cache ─────────────────────

    async def get_cached_media(self, query: str) -> list[MediaCacheRow]:
        result = await self.session.execute(
            select(MediaCacheRow).where(MediaCacheRow.query == query)
        )
        return list(result.scalars().all())

    async def cache_media(self, media: MediaCacheRow) -> MediaCacheRow:
        self.session.add(media)
        await self.session.commit()
        return media
```

---

## 4) Alembic Configuration

### `alembic.ini`
```ini
[alembic]
script_location = app/db/migrations
sqlalchemy.url = sqlite+aiosqlite:///./data/deck-me.db

[loggers]
keys = root,sqlalchemy,alembic

[logger_alembic]
level = INFO
handlers =
qualname = alembic
```

### `app/db/migrations/env.py`
```python
from alembic import context
from sqlalchemy import engine_from_config
from app.db.models import Base

target_metadata = Base.metadata

def run_migrations_offline():
    context.configure(url=config.get_main_option("sqlalchemy.url"), target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online():
    connectable = engine_from_config(config.get_section(config.config_ini_section))
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
```

---

## 5) Filesystem Layout

```
DATA_DIR/                            # ./data in dev, ~/.deck-me in prod
│
├── deck-me.db                       # SQLite database
│
├── research/
│   └── <rs_id>/                     # e.g. rs_01JKXYZ...
│       ├── snapshot.json            # full ResearchSnapshot (canonical JSON)
│       ├── report.md                # human-readable markdown narrative
│       └── raw_trace.json           # raw LLM response (for debugging)
│
├── decks/
│   └── <dk_id>/                     # e.g. dk_01JKXYZ...
│       ├── preview.html             # self-contained Reveal.js HTML
│       ├── assets/                  # CSS, JS, fonts for the deck
│       └── media/                   # symlinks or copies of media files
│
├── media/
│   └── <ma_id>.<ext>               # e.g. ma_01JKXYZ.jpg
│                                    # original filename NOT preserved (use ID)
│
├── exports/
│   └── <dk_id>/
│       └── deck.pdf                 # exported PDF
│
└── logs/
    └── deck-me.log                  # rotating JSON log file
```

### Path Rules (Binding)
1. All paths stored in the database are **relative to DATA_DIR**
2. Never store absolute paths in database rows
3. Use `app/utils/paths.py` to resolve full paths at runtime
4. All IDs in filesystem paths use the full prefixed ULID (e.g., `rs_01JKXYZ...`)
5. Media files use their `ma_<ulid>` as filename — original filenames are discarded
6. The `data/` directory (or `~/.deck-me/`) MUST be in `.gitignore`

### File Size Limits
| Content                | Expected Size | Max Size    |
|------------------------|---------------|-------------|
| snapshot.json          | 20–100 KB     | 1 MB        |
| report.md              | 5–50 KB       | 500 KB      |
| raw_trace.json         | 10–500 KB     | 5 MB        |
| preview.html           | 50–200 KB     | 2 MB        |
| media file             | 100 KB–5 MB   | 10 MB       |
| deck.pdf               | 1–20 MB       | 50 MB       |

---

## 6) Backup & Reset

### Backup
```bash
# Full backup
cp -r data/ data-backup-$(date +%Y%m%d)/

# Database only
cp data/deck-me.db data/deck-me.db.bak
```

### Reset
```bash
# Full reset (WARNING: deletes all data)
rm -rf data/*
cd apps/backend && alembic upgrade head

# Reset media cache only
rm -rf data/media/*

# Reset exports only
rm -rf data/exports/*
```
