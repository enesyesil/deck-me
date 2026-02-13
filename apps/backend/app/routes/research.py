"""Research routes — POST/GET research runs and snapshots."""

from __future__ import annotations

import json
from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.engine import get_session, get_background_session
from app.db.repository import Repository
from app.models.common import success, error
from app.models.research import ResearchRunRequest
from app.services.research_service import ResearchService
from app.utils.paths import research_dir

router = APIRouter(prefix="/research", tags=["research"])


def _get_service(session: AsyncSession = Depends(get_session)) -> ResearchService:
    return ResearchService(repo=Repository(session))


@router.get("")
async def list_research(
    session: AsyncSession = Depends(get_session),
) -> dict:  # type: ignore[type-arg]
    """List all research runs."""
    repo = Repository(session)
    runs = await repo.list_research_runs()
    return success([
        {
            "id": run.id,
            "status": run.status,
            "snapshot_id": run.snapshot_id,
            "provider_id": run.provider_id,
            "model": run.model,
            "duration_ms": run.duration_ms,
            "created_at": str(run.created_at),
            "topic": (run.request_json or {}).get("topic", ""),
        }
        for run in runs
    ])


async def _run_research_in_background(run_id: str) -> None:
    """Execute research with its own DB session (not request-scoped)."""
    async with get_background_session() as session:
        service = ResearchService(repo=Repository(session))
        await service.execute_run(run_id)


@router.post("")
async def create_research(
    request: ResearchRunRequest,
    background: BackgroundTasks,
    service: ResearchService = Depends(_get_service),
) -> dict:  # type: ignore[type-arg]
    """Create a research run and start processing in background."""
    run = await service.create_run(request)
    background.add_task(_run_research_in_background, run.id)
    return success({"id": run.id, "status": run.status})


@router.get("/{run_id}")
async def get_research_run(
    run_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:  # type: ignore[type-arg]
    """Get the status of a research run."""
    repo = Repository(session)
    run = await repo.get_research_run(run_id)
    if not run:
        return error("NOT_FOUND", f"Research run '{run_id}' not found")

    request_data = run.request_json or {}
    mode = "agentic" if request_data.get("depth") == "deep" else "single_pass"
    iterations_completed: int | None = None
    quality_score: float | None = None
    threshold_met: bool | None = None

    if mode == "agentic":
        metadata = run.token_usage if isinstance(run.token_usage, dict) else {}
        maybe_iterations = metadata.get("iterations_completed")
        if isinstance(maybe_iterations, int):
            iterations_completed = maybe_iterations

        maybe_quality = metadata.get("quality_score")
        if isinstance(maybe_quality, (int, float)):
            quality_score = float(maybe_quality)

        maybe_threshold = metadata.get("threshold_met")
        if isinstance(maybe_threshold, bool):
            threshold_met = maybe_threshold

        if iterations_completed is None:
            iteration_rows = await repo.list_research_iterations(run_id)
            iterations_completed = len([row for row in iteration_rows if row.agent == "critic"])

        if run.snapshot_id and (quality_score is None or threshold_met is None):
            snapshot_file = research_dir(run.snapshot_id) / "snapshot.json"
            if snapshot_file.exists():
                snapshot_data = json.loads(snapshot_file.read_text(encoding="utf-8"))
                if quality_score is None:
                    value = snapshot_data.get("qualityScore")
                    if isinstance(value, (int, float)):
                        quality_score = float(value)
                if threshold_met is None and quality_score is not None:
                    threshold_met = quality_score >= 0.8

    return success({
        "id": run.id,
        "status": run.status,
        "snapshot_id": run.snapshot_id,
        "provider_id": run.provider_id,
        "model": run.model,
        "duration_ms": run.duration_ms,
        "token_usage": run.token_usage,
        "error": run.error_json,
        "created_at": str(run.created_at),
        "mode": mode,
        "iterations_completed": iterations_completed,
        "quality_score": quality_score,
        "threshold_met": threshold_met,
    })


@router.get("/{run_id}/iterations")
async def get_research_iterations(
    run_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:  # type: ignore[type-arg]
    """Get ordered deep-research iteration trace events for a run."""
    repo = Repository(session)
    run = await repo.get_research_run(run_id)
    if not run:
        return error("NOT_FOUND", f"Research run '{run_id}' not found")

    rows = await repo.list_research_iterations(run_id)
    parsed = []
    for row in rows:
        content: dict | str
        try:
            content = json.loads(row.content)
        except json.JSONDecodeError:
            content = row.content
        parsed.append({
            "id": row.id,
            "step_number": row.step_number,
            "agent": row.agent,
            "content": content,
            "created_at": str(row.created_at),
        })
    return success(parsed)


@router.get("/{run_id}/snapshot")
async def get_snapshot(
    run_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:  # type: ignore[type-arg]
    """Get the research snapshot for a completed run."""
    repo = Repository(session)
    run = await repo.get_research_run(run_id)
    if not run:
        return error("NOT_FOUND", f"Research run '{run_id}' not found")
    if not run.snapshot_id:
        return error("NOT_READY", "Research run has not completed yet")

    # Load snapshot from filesystem
    snapshot_file = research_dir(run.snapshot_id) / "snapshot.json"
    if not snapshot_file.exists():
        return error("NOT_FOUND", "Snapshot file not found on disk")

    snapshot_data = json.loads(snapshot_file.read_text(encoding="utf-8"))
    return success(snapshot_data)
