"""Reveal.js renderer — converts SlidePlan → HTML file."""

from __future__ import annotations

from pathlib import Path

import structlog
from jinja2 import Environment, FileSystemLoader

from app.models.deck import SlidePlan
from app.planner.theme_loader import load_theme

logger = structlog.get_logger()

TEMPLATES_DIR = Path(__file__).parent / "templates"


class DeckRenderer:
    """Render a SlidePlan into a self-contained Reveal.js HTML file."""

    def __init__(self) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(TEMPLATES_DIR)),
            autoescape=False,  # HTML output, not user-facing
        )

    def render(self, plan: SlidePlan, output_path: Path) -> Path:
        """Render the plan to an HTML file."""
        template = self._env.get_template("base.html")
        theme = load_theme(plan.theme_id)

        # Build slides data for template
        slides_data = [s.model_dump() for s in plan.slides]

        html = template.render(
            title=plan.slides[0].title if plan.slides else "Presentation",
            theme=theme,
            slides=slides_data,
        )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(html, encoding="utf-8")

        logger.info(
            "deck_rendered",
            plan_id=plan.id,
            output=str(output_path),
            slides=len(plan.slides),
        )

        return output_path
