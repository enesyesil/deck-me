"""Integration-style tests for research iteration API route handlers."""

from app.db.models import ResearchIterationRow, ResearchRunRow
from app.db.repository import Repository
from app.routes.research import get_research_iterations, get_research_run
from app.utils.ids import generate_id


async def test_get_research_iterations_returns_ordered_parsed_content(db_session):
    repo = Repository(db_session)
    run_id = generate_id("research_run")
    run = ResearchRunRow(
        id=run_id,
        status="running",
        provider_id="openai",
        model="gpt-4o",
        request_json={"topic": "AI", "depth": "deep"},
    )
    await repo.create_research_run(run)

    await repo.create_research_iteration(
        ResearchIterationRow(
            id=generate_id("research_run"),
            run_id=run_id,
            step_number=1,
            agent="researcher",
            content='{"message":"Searching for AI trends","event_kind":"search"}',
        )
    )
    await repo.create_research_iteration(
        ResearchIterationRow(
            id=generate_id("research_run"),
            run_id=run_id,
            step_number=2,
            agent="critic",
            content='{"message":"Score 0.71","event_kind":"critique"}',
        )
    )

    response = await get_research_iterations(run_id=run_id, session=db_session)
    assert response["ok"] is True
    data = response["data"]
    assert len(data) == 2
    assert data[0]["step_number"] == 1
    assert data[0]["content"]["event_kind"] == "search"
    assert data[1]["agent"] == "critic"


async def test_get_research_run_includes_agentic_metadata(db_session):
    repo = Repository(db_session)
    run_id = generate_id("research_run")
    run = ResearchRunRow(
        id=run_id,
        status="running",
        provider_id="openai",
        model="gpt-4o",
        request_json={"topic": "AI", "depth": "deep"},
        token_usage={
            "mode": "agentic",
            "iterations_completed": 2,
            "quality_score": 0.71,
            "threshold_met": False,
        },
    )
    await repo.create_research_run(run)

    response = await get_research_run(run_id=run_id, session=db_session)
    assert response["ok"] is True
    data = response["data"]
    assert data["mode"] == "agentic"
    assert data["iterations_completed"] == 2
    assert data["quality_score"] == 0.71
    assert data["threshold_met"] is False
