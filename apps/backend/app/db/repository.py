"""Repository — CRUD operations for all entities."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ResearchRunRow,
    ResearchSnapshotRow,
    CitationRow,
    SlidePlanRow,
    DeckArtifactRow,
    MediaCacheRow,
    ResearchIterationRow,
)


class Repository:
    """Data access layer wrapping async SQLAlchemy session."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ─── Research Runs ──────────────────────────────

    async def create_research_run(self, run: ResearchRunRow) -> ResearchRunRow:
        self._session.add(run)
        await self._session.commit()
        await self._session.refresh(run)
        return run

    async def get_research_run(self, run_id: str) -> ResearchRunRow | None:
        return await self._session.get(ResearchRunRow, run_id)

    async def update_research_run(self, run: ResearchRunRow) -> None:
        await self._session.merge(run)
        await self._session.commit()

    async def list_research_runs(self, limit: int = 50) -> list[ResearchRunRow]:
        stmt = (
            select(ResearchRunRow)
            .order_by(ResearchRunRow.created_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ─── Research Snapshots ─────────────────────────

    async def create_snapshot(self, snapshot: ResearchSnapshotRow) -> ResearchSnapshotRow:
        self._session.add(snapshot)
        await self._session.commit()
        await self._session.refresh(snapshot)
        return snapshot

    async def get_snapshot(self, snapshot_id: str) -> ResearchSnapshotRow | None:
        return await self._session.get(ResearchSnapshotRow, snapshot_id)

    async def list_snapshots(self, limit: int = 50) -> list[ResearchSnapshotRow]:
        stmt = (
            select(ResearchSnapshotRow)
            .order_by(ResearchSnapshotRow.created_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ─── Citations ──────────────────────────────────

    async def create_citations(self, citations: list[CitationRow]) -> None:
        self._session.add_all(citations)
        await self._session.commit()

    async def get_citations_for_snapshot(self, snapshot_id: str) -> list[CitationRow]:
        stmt = select(CitationRow).where(CitationRow.snapshot_id == snapshot_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def create_research_iteration(
        self,
        iteration: ResearchIterationRow,
    ) -> ResearchIterationRow:
        self._session.add(iteration)
        await self._session.commit()
        await self._session.refresh(iteration)
        return iteration

    async def list_research_iterations(
        self,
        run_id: str,
        limit: int = 500,
    ) -> list[ResearchIterationRow]:
        stmt = (
            select(ResearchIterationRow)
            .where(ResearchIterationRow.run_id == run_id)
            .order_by(ResearchIterationRow.step_number.asc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ─── Slide Plans ────────────────────────────────

    async def create_slide_plan(self, plan: SlidePlanRow) -> SlidePlanRow:
        self._session.add(plan)
        await self._session.commit()
        await self._session.refresh(plan)
        return plan

    async def get_slide_plan(self, plan_id: str) -> SlidePlanRow | None:
        return await self._session.get(SlidePlanRow, plan_id)

    # ─── Deck Artifacts ─────────────────────────────

    async def create_deck(self, deck: DeckArtifactRow) -> DeckArtifactRow:
        self._session.add(deck)
        await self._session.commit()
        await self._session.refresh(deck)
        return deck

    async def get_deck(self, deck_id: str) -> DeckArtifactRow | None:
        return await self._session.get(DeckArtifactRow, deck_id)

    async def update_deck(self, deck: DeckArtifactRow) -> None:
        await self._session.merge(deck)
        await self._session.commit()

    async def list_decks(self, limit: int = 50) -> list[DeckArtifactRow]:
        stmt = (
            select(DeckArtifactRow)
            .order_by(DeckArtifactRow.created_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ─── Media Cache ────────────────────────────────

    async def get_media_cache(self, query: str) -> MediaCacheRow | None:
        stmt = select(MediaCacheRow).where(MediaCacheRow.query == query)
        result = await self._session.execute(stmt)
        return result.scalars().first()

    async def create_media_cache(self, cache: MediaCacheRow) -> MediaCacheRow:
        self._session.add(cache)
        await self._session.commit()
        await self._session.refresh(cache)
        return cache
