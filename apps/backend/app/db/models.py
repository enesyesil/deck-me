"""SQLAlchemy ORM models — mirrors 00_data_model_contracts.md."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Integer, String, Text, Float
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ResearchRunRow(Base):
    __tablename__ = "research_runs"

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    status: Mapped[str] = mapped_column(String(20), default="queued")
    provider_id: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(50))
    request_json: Mapped[dict] = mapped_column(JSON)  # type: ignore[type-arg]
    snapshot_id: Mapped[str | None] = mapped_column(String(30), nullable=True)
    token_usage: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # type: ignore[type-arg]
    error_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # type: ignore[type-arg]
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ResearchSnapshotRow(Base):
    __tablename__ = "research_snapshots"

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    run_id: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(Text)
    provider_id: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(50))
    section_count: Mapped[int] = mapped_column(Integer, default=0)
    citation_count: Mapped[int] = mapped_column(Integer, default=0)
    artifact_dir: Mapped[str] = mapped_column(Text)  # relative to DATA_DIR


class CitationRow(Base):
    __tablename__ = "citations"

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(String(30))
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, default="")
    publisher: Mapped[str] = mapped_column(Text, default="")
    author: Mapped[str] = mapped_column(Text, default="")


class SlidePlanRow(Base):
    __tablename__ = "slide_plans"

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    snapshot_id: Mapped[str] = mapped_column(String(30))
    theme_id: Mapped[str] = mapped_column(String(30), default="minimal-classic")
    slide_count: Mapped[int] = mapped_column(Integer, default=0)
    plan_json: Mapped[dict] = mapped_column(JSON)  # type: ignore[type-arg]


class DeckArtifactRow(Base):
    __tablename__ = "deck_artifacts"

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    plan_id: Mapped[str] = mapped_column(String(30))
    snapshot_id: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    preview_html_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    exported_pdf_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # type: ignore[type-arg]


class MediaCacheRow(Base):
    __tablename__ = "media_cache"

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    query: Mapped[str] = mapped_column(Text)
    results_json: Mapped[dict] = mapped_column(JSON)  # type: ignore[type-arg]
    local_paths: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # type: ignore[type-arg]


class ResearchIterationRow(Base):
    __tablename__ = "research_iterations"
    __allow_unmapped__ = True

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    run_id: Mapped[str] = mapped_column(String(30))
    step_number: Mapped[int] = mapped_column(Integer)
    agent: Mapped[str] = mapped_column(String(30))  # "researcher", "critic"
    content: Mapped[str] = mapped_column(Text)
