"""Repository tests for research iteration persistence."""

from app.db.models import ResearchIterationRow
from app.db.repository import Repository
from app.utils.ids import generate_id


async def test_create_and_list_research_iterations(db_session):
    repo = Repository(db_session)
    run_id = generate_id("research_run")

    first = ResearchIterationRow(
        id=generate_id("research_run"),
        run_id=run_id,
        step_number=1,
        agent="researcher",
        content='{"message":"searching"}',
    )
    second = ResearchIterationRow(
        id=generate_id("research_run"),
        run_id=run_id,
        step_number=2,
        agent="critic",
        content='{"message":"scored"}',
    )
    await repo.create_research_iteration(first)
    await repo.create_research_iteration(second)

    rows = await repo.list_research_iterations(run_id)
    assert len(rows) == 2
    assert rows[0].step_number == 1
    assert rows[1].step_number == 2
    assert rows[1].agent == "critic"
