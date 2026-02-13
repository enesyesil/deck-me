"""Research service — orchestrates the full research pipeline."""

from __future__ import annotations

import time
from typing import Any

import structlog

from app.db.models import ResearchRunRow, ResearchSnapshotRow, CitationRow
from app.db.repository import Repository
from app.models.research import ResearchRunRequest, ResearchSnapshot
from app.normalizers.openai_normalizer import OpenAINormalizer
from app.providers.base import ProviderError
from app.providers.registry import get_provider
from app.services.deep_research_service import DeepResearchService
from app.utils.ids import generate_id
from app.utils.paths import research_dir
from app.ws.progress import progress_manager

logger = structlog.get_logger()


class ResearchService:
    """Orchestrates research: provider → normalizer → storage."""

    def __init__(self, repo: Repository) -> None:
        self._repo = repo
        self._normalizer = OpenAINormalizer()

    async def create_run(self, request: ResearchRunRequest) -> ResearchRunRow:
        """Create a queued research run in the database."""
        # Deep mode is OpenAI-only in v1. We still persist unsupported provider runs
        # so execute_run can return a deterministic DEEP_UNSUPPORTED_PROVIDER error.
        if request.depth == "deep" and request.provider != "openai":
            run = ResearchRunRow(
                id=generate_id("research_run"),
                status="queued",
                provider_id=request.provider,
                model="unsupported-for-deep",
                request_json=request.model_dump(),
            )
            return await self._repo.create_research_run(run)

        provider = get_provider(request.provider)

        run = ResearchRunRow(
            id=generate_id("research_run"),
            status="queued",
            provider_id=provider.provider_name,
            model=provider.model_name,
            request_json=request.model_dump(),
        )
        return await self._repo.create_research_run(run)

    async def execute_run(self, run_id: str) -> ResearchSnapshot | None:
        """Execute a research run: call LLM → normalize → save."""
        run = await self._repo.get_research_run(run_id)
        if not run:
            logger.error("run_not_found", run_id=run_id)
            return None

        run.status = "running"
        await self._repo.update_research_run(run)

        start = time.time()

        try:
            request_data = run.request_json
            depth = str(request_data.get("depth", "standard"))

            await self._broadcast_progress(run_id, {
                "progress": 0.1,
                "stage": "starting",
                "message": "Starting research run...",
                "event_kind": "status",
                "agent": "system",
            })

            raw_trace = ""
            token_usage: dict[str, Any] | None = None
            provider_id = run.provider_id
            model_name = run.model

            if depth == "deep":
                if run.provider_id != "openai":
                    run.status = "error"
                    run.error_json = {
                        "code": "DEEP_UNSUPPORTED_PROVIDER",
                        "message": "Deep research currently supports only provider='openai'.",
                    }
                    run.duration_ms = int((time.time() - start) * 1000)
                    await self._repo.update_research_run(run)
                    await self._broadcast_progress(run_id, {
                        "progress": 0.0,
                        "stage": "error",
                        "message": "Deep research supports only OpenAI in v1.",
                        "event_kind": "status",
                        "agent": "system",
                        "error": "DEEP_UNSUPPORTED_PROVIDER",
                    })
                    return None

                deep_service = DeepResearchService(repo=self._repo)
                deep_result = await deep_service.execute(
                    run_id=run_id,
                    topic=request_data.get("topic", ""),
                    audience=request_data.get("audience", "general"),
                    tone=request_data.get("tone", "neutral"),
                    request_data=request_data,
                )
                snapshot = deep_result.snapshot
                raw_trace = deep_result.raw_trace
                token_usage = deep_result.token_usage or {}
                token_usage["mode"] = "agentic"
                token_usage["iterations_completed"] = deep_result.iterations_completed
                token_usage["quality_score"] = deep_result.quality_score
                token_usage["threshold_met"] = deep_result.threshold_met
                provider_id = snapshot.provider.id
                model_name = snapshot.provider.model

            else:
                provider = get_provider(run.provider_id)
                result = await provider.research(
                    topic=request_data.get("topic", ""),
                    audience=request_data.get("audience", "general"),
                    tone=request_data.get("tone", "neutral"),
                    scope=request_data.get("scope"),
                    depth=depth,
                    max_sections=request_data.get("output_prefs", {}).get("max_sections", 8),
                )

                await self._broadcast_progress(run_id, {
                    "progress": 0.5,
                    "stage": "normalizing",
                    "message": "Normalizing provider output...",
                    "event_kind": "status",
                    "agent": "system",
                })

                snapshot = self._normalizer.normalize(
                    result.raw_text,
                    provider_id=result.provider,
                    model=result.model,
                    request_data=request_data,
                    token_usage=result.token_usage,
                )
                raw_trace = result.raw_text
                token_usage = result.token_usage
                provider_id = result.provider
                model_name = result.model

            await self._broadcast_progress(run_id, {
                "progress": 0.9,
                "stage": "saving",
                "message": "Saving research artifacts...",
                "event_kind": "status",
                "agent": "system",
            })

            # 5. Save to filesystem
            self._save_artifacts(snapshot, raw_trace)

            # 6. Save to database
            snapshot_row = ResearchSnapshotRow(
                id=snapshot.id,
                run_id=run_id,
                title=snapshot.title,
                provider_id=provider_id,
                model=model_name,
                section_count=len(snapshot.sections),
                citation_count=len(snapshot.citations),
                artifact_dir=f"research/{snapshot.id}",
            )
            await self._repo.create_snapshot(snapshot_row)

            # Save citations
            if snapshot.citations:
                citation_rows = [
                    CitationRow(
                        id=c.id,
                        snapshot_id=snapshot.id,
                        url=c.url,
                        title=c.title,
                        publisher=c.publisher,
                        author=c.author,
                    )
                    for c in snapshot.citations
                ]
                await self._repo.create_citations(citation_rows)

            # 7. Update run status
            duration_ms = int((time.time() - start) * 1000)
            run.status = "done"
            run.snapshot_id = snapshot.id
            run.token_usage = token_usage
            run.duration_ms = duration_ms
            await self._repo.update_research_run(run)

            await self._broadcast_progress(run_id, {
                "progress": 1.0,
                "stage": "done",
                "snapshot_id": snapshot.id,
                "message": "Research run complete.",
                "event_kind": "status",
                "agent": "system",
            })

            logger.info(
                "research_run_complete",
                run_id=run_id,
                snapshot_id=snapshot.id,
                duration_ms=duration_ms,
            )
            return snapshot

        except ProviderError as e:
            run.status = "error"
            run.error_json = {"code": type(e).__name__, "message": str(e)}
            run.duration_ms = int((time.time() - start) * 1000)
            await self._repo.update_research_run(run)

            await self._broadcast_progress(run_id, {
                "progress": 0,
                "stage": "error",
                "error": str(e),
                "message": str(e),
                "event_kind": "status",
                "agent": "system",
            })

            logger.error("research_run_failed", run_id=run_id, error=str(e))
            return None

        except Exception as e:
            run.status = "error"
            run.error_json = {"code": "INTERNAL", "message": str(e)}
            run.duration_ms = int((time.time() - start) * 1000)
            await self._repo.update_research_run(run)
            await self._broadcast_progress(run_id, {
                "progress": 0,
                "stage": "error",
                "error": str(e),
                "message": "Unexpected research pipeline error.",
                "event_kind": "status",
                "agent": "system",
            })
            logger.exception("research_run_unexpected_error", run_id=run_id)
            return None

    def _save_artifacts(self, snapshot: ResearchSnapshot, raw_text: str) -> None:
        """Save snapshot artifacts to filesystem."""
        artifact_dir = research_dir(snapshot.id)
        artifact_dir.mkdir(parents=True, exist_ok=True)

        # snapshot.json
        (artifact_dir / "snapshot.json").write_text(
            snapshot.model_dump_json(indent=2, by_alias=True),
            encoding="utf-8",
        )

        # raw_trace.json
        (artifact_dir / "raw_trace.json").write_text(raw_text, encoding="utf-8")

        # report.md (human-readable)
        md_lines = [f"# {snapshot.title}\n", f"{snapshot.summary}\n"]
        for section in snapshot.sections:
            md_lines.append(f"\n## {section.heading}\n")
            for bullet in section.summary_bullets:
                md_lines.append(f"- {bullet}")
        (artifact_dir / "report.md").write_text(
            "\n".join(md_lines), encoding="utf-8"
        )

        logger.info("artifacts_saved", snapshot_id=snapshot.id, path=str(artifact_dir))

    async def _broadcast_progress(self, run_id: str, payload: dict[str, Any]) -> None:
        """Emit progress payload with backward-compatible run id aliases."""
        envelope = {"id": run_id, "run_id": run_id, **payload}
        await progress_manager.broadcast("research_progress", envelope)
