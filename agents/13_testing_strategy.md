# 13 — Testing Strategy

> Comprehensive testing plan for Deck-Me.  
> Covers unit, integration, and end-to-end testing for both backend and frontend.

---

## 1) Test Pyramid

```
          ┌──────────┐
          │   E2E    │   Tauri desktop smoke tests
          │  (rare)  │   Full pipeline: research → deck → PDF
          ├──────────┤
          │ Integr.  │   API routes with mocked LLM
          │          │   DB + service layer
          │          │   Media pipeline with mocked Wikimedia
          ├──────────┤
          │   Unit   │   Normalizer, planner, renderer
          │  (many)  │   Models, validators, ID generation
          │          │   Utility functions
          └──────────┘
```

---

## 2) Backend Testing

### Directory Structure
```
apps/backend/tests/
├── conftest.py              # shared fixtures
├── fixtures/
│   ├── openai_response.json # mock OpenAI API response
│   ├── research_snapshot.json # valid ResearchSnapshot
│   └── slide_plan.json      # valid SlidePlan
├── unit/
│   ├── test_normalizer.py
│   ├── test_planner.py
│   ├── test_renderer.py
│   ├── test_ids.py
│   ├── test_config.py
│   └── test_models.py
└── integration/
    ├── test_research_pipeline.py
    └── test_export_pipeline.py
```

### `conftest.py`
```python
"""Shared test fixtures for all backend tests."""

import json
import pytest
from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.db.models import Base

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir():
    return FIXTURES_DIR


@pytest.fixture
def openai_response():
    return json.loads((FIXTURES_DIR / "openai_response.json").read_text())


@pytest.fixture
def research_snapshot():
    from app.models.research import ResearchSnapshot
    data = json.loads((FIXTURES_DIR / "research_snapshot.json").read_text())
    return ResearchSnapshot(**data)


@pytest.fixture
def slide_plan():
    from app.models.deck import SlidePlan
    data = json.loads((FIXTURES_DIR / "slide_plan.json").read_text())
    return SlidePlan(**data)


@pytest.fixture
async def db_session():
    """In-memory SQLite session for testing."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest.fixture
def sample_request():
    from app.models.research import ResearchRunRequest
    return ResearchRunRequest(
        topic="Artificial Intelligence History",
        audience="general",
        tone="neutral",
        outputPrefs={"maxSections": 8, "includeCitations": True, "includeVisualQueries": True},
    )
```

### Key Unit Tests

```python
# tests/unit/test_ids.py
from app.utils.ids import generate_id

def test_generate_id_has_prefix():
    id = generate_id("research_run")
    assert id.startswith("rr_")

def test_generate_id_is_unique():
    ids = {generate_id("deck") for _ in range(100)}
    assert len(ids) == 100

def test_generate_id_rejects_unknown_type():
    import pytest
    with pytest.raises(ValueError):
        generate_id("unknown_type")
```

```python
# tests/unit/test_models.py
import pytest
from app.models.research import ResearchRunRequest, ResearchSnapshot

def test_request_requires_topic():
    with pytest.raises(Exception):
        ResearchRunRequest(topic="hi")  # too short (min 5)

def test_request_valid():
    req = ResearchRunRequest(topic="Climate Change Impacts")
    assert req.topic == "Climate Change Impacts"
    assert req.audience == "general"

def test_snapshot_requires_sections():
    with pytest.raises(Exception):
        ResearchSnapshot(title="Test", provider={"id": "openai", "model": "gpt-4o"}, request={}, sections=[])
```

```python
# tests/unit/test_planner.py
import pytest
from app.planner.slide_planner import SlidePlanner

@pytest.mark.asyncio
async def test_rule_based_plan_creates_slides(research_snapshot):
    planner = SlidePlanner()
    plan = await planner.plan(research_snapshot, max_slides=10)

    assert len(plan.slides) > 0
    assert len(plan.slides) <= 10
    assert plan.slides[0].type == "title"

@pytest.mark.asyncio
async def test_plan_respects_max_slides(research_snapshot):
    planner = SlidePlanner()
    plan = await planner.plan(research_snapshot, max_slides=5)
    assert len(plan.slides) <= 5

@pytest.mark.asyncio
async def test_bibliography_slide_added(research_snapshot):
    planner = SlidePlanner()
    plan = await planner.plan(research_snapshot)
    last_slide = plan.slides[-1]
    assert last_slide.type == "bibliography"
```

### Integration Tests

```python
# tests/integration/test_research_pipeline.py
import pytest
from unittest.mock import AsyncMock, patch
from app.services.research_service import ResearchService
from app.db.repository import Repository

@pytest.mark.asyncio
async def test_research_pipeline_end_to_end(db_session, sample_request):
    """Test full pipeline with mocked LLM."""
    repo = Repository(db_session)

    # Mock the provider
    mock_provider = AsyncMock()
    mock_provider.research.return_value = '{"title": "AI", "sections": [{"heading": "Intro", "summaryBullets": ["P1", "P2", "P3"]}], "citations": []}'
    mock_provider.provider_name.return_value = "openai"
    mock_provider.model_name.return_value = "gpt-4o"

    mock_registry = {"openai": mock_provider}

    with patch("app.services.research_service.get_provider", side_effect=lambda name: mock_registry[name]):
        service = ResearchService(repo=repo, registry=mock_registry, settings=None)
        run = await service.create_run(sample_request)
        await service.execute_run(run.id)

        # Verify run completed
        updated_run = await repo.get_research_run(run.id)
        assert updated_run.status == "done"
        assert updated_run.snapshot_id is not None
```

---

## 3) Frontend Testing

### Tools
- **Vitest**: Unit tests for hooks, stores, utilities
- **React Testing Library**: Component rendering tests
- **Playwright**: E2E browser tests (optional)

### Key Tests

```typescript
// __tests__/stores/appStore.test.ts
import { describe, it, expect } from 'vitest';
import { useAppStore } from '@/stores/appStore';

describe('appStore', () => {
  it('toggles sidebar', () => {
    const store = useAppStore.getState();
    expect(store.sidebarCollapsed).toBe(false);
    store.toggleSidebar();
    expect(useAppStore.getState().sidebarCollapsed).toBe(true);
  });
});
```

```typescript
// __tests__/lib/api.test.ts
import { describe, it, expect, vi } from 'vitest';
import { api } from '@/lib/api';

describe('ApiClient', () => {
  it('returns data on success', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      json: () => Promise.resolve({ ok: true, data: { id: 'rr_123' } }),
    });

    const result = await api.post('/research', { topic: 'AI' });
    expect(result.id).toBe('rr_123');
  });

  it('throws on error response', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      json: () => Promise.resolve({ ok: false, error: { code: 'AUTH', message: 'bad key' } }),
    });

    await expect(api.post('/research', { topic: 'AI' })).rejects.toThrow();
  });
});
```

---

## 4) Test Fixtures

### `fixtures/openai_response.json`
```json
{
  "title": "The History of Artificial Intelligence",
  "summary": "A comprehensive overview of AI development from its theoretical foundations to modern applications.",
  "sections": [
    {
      "heading": "Early Foundations (1940s-1950s)",
      "summaryBullets": [
        "Alan Turing proposed the concept of machine intelligence in 1950",
        "The Dartmouth Conference in 1956 coined the term 'Artificial Intelligence'",
        "Early AI research focused on symbolic reasoning and problem solving"
      ],
      "keyDates": ["1950: Turing Test proposed", "1956: Dartmouth Conference"],
      "claims": [
        {
          "text": "The Dartmouth Conference is considered the birthplace of AI as a field",
          "citationIds": [0],
          "confidence": "high"
        }
      ],
      "visualSuggestions": [
        {
          "type": "image",
          "query": "Alan Turing portrait 1950",
          "preferredSource": "wikimedia",
          "whyThisVisual": "Shows the founder of theoretical AI",
          "placementHint": "hero"
        }
      ]
    }
  ],
  "citations": [
    {
      "url": "https://en.wikipedia.org/wiki/Dartmouth_Conferences_(AI)",
      "title": "Dartmouth Conferences",
      "publisher": "Wikipedia",
      "author": "Various",
      "snippet": "The Dartmouth Summer Research Project on Artificial Intelligence was a 1956 summer workshop."
    }
  ]
}
```

---

## 5) Running Tests

```bash
# All backend tests
cd apps/backend && pytest -v --cov=app --cov-report=term-missing

# Unit tests only
cd apps/backend && pytest tests/unit -v

# Integration tests only
cd apps/backend && pytest tests/integration -v -m integration

# Frontend tests
cd apps/frontend && pnpm test

# Watch mode
cd apps/backend && pytest --watch  # requires pytest-watch
cd apps/frontend && pnpm test:watch

# From root (via Makefile)
make test
```

---

## 6) Coverage Goals

| Component          | Target Coverage | Priority |
|--------------------|-----------------|----------|
| `normalizers/`     | 90%+            | Critical |
| `models/`          | 85%+            | High     |
| `planner/`         | 80%+            | High     |
| `renderer/`        | 75%+            | Medium   |
| `utils/`           | 90%+            | High     |
| `routes/`          | 70%+            | Medium   |
| `services/`        | 70%+            | Medium   |
| `providers/`       | 60%+            | Lower (mocked) |
| Frontend stores    | 80%+            | High     |
| Frontend hooks     | 70%+            | Medium   |
