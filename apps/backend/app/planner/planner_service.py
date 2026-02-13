"""Planner service — orchestrates slide plan creation from a snapshot."""

from __future__ import annotations

import json
import structlog

from app.db.models import SlidePlanRow
from app.db.repository import Repository
from app.models.research import ResearchSnapshot
from app.models.deck import SlidePlan, DeckCreateRequest
from app.planner.layout_engine import assign_layout
from app.planner.theme_loader import load_theme
from app.utils.ids import generate_id
from app.utils.paths import research_dir

logger = structlog.get_logger()


class PlannerService:
    """Create slide plans from research snapshots."""

    def __init__(self, repo: Repository) -> None:
        self._repo = repo

    async def plan_from_snapshot(
        self,
        snapshot: ResearchSnapshot,
        request: DeckCreateRequest,
    ) -> SlidePlan:
        """Build a slide plan, persist it, and return."""
        # Load theme to validate it exists
        theme = load_theme(request.theme_id)

        # Run layout engine
        plan = assign_layout(
            snapshot,
            theme_id=request.theme_id,
            max_slides=request.max_slides,
            max_words_per_slide=request.max_words_per_slide,
            visual_density=request.visual_density,
        )

        # Save to DB
        plan_row = SlidePlanRow(
            id=plan.id,
            snapshot_id=snapshot.id,
            theme_id=request.theme_id,
            slide_count=len(plan.slides),
            plan_json=json.loads(plan.model_dump_json(by_alias=True)),
        )
        await self._repo.create_slide_plan(plan_row)

        # Save plan.json to filesystem alongside snapshot
        plan_path = research_dir(snapshot.id) / "plan.json"
        plan_path.write_text(plan.model_dump_json(indent=2, by_alias=True), encoding="utf-8")

        logger.info(
            "slide_plan_created",
            plan_id=plan.id,
            snapshot_id=snapshot.id,
            slide_count=len(plan.slides),
            theme=request.theme_id,
        )

        return plan
