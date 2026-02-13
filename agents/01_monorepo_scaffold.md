# 01 — Monorepo Scaffold

> Step-by-step instructions for creating the Deck-Me monorepo from scratch.  
> This file is the single source of truth for folder structure and initial file content.

---

## 1) Final Directory Tree (Complete)

```
deck-me/                             # repo root
│
├── agents/                          # AI agent execution guides (you are here)
│   ├── 00_master_architecture.md
│   ├── 00_repo_conventions.md
│   ├── 00_data_model_contracts.md
│   ├── 01_monorepo_scaffold.md      # ← this file
│   ├── 01_local_dev_workflow.md
│   ├── 02_desktop_ui_shell.md
│   ├── 03–13_*.md                   # remaining agent specs
│
├── docs/                            # human-readable documentation
│   ├── ARCHITECTURE.md
│   ├── DATA_MODELS.md
│   ├── DECISIONS.md
│   ├── DEV_SETUP.md
│   ├── API.md
│   ├── PROVIDER_INTERFACE.md
│   ├── UI_GUIDE.md
│   ├── THEMES.md
│   ├── RELEASE.md
│   ├── SECURITY.md
│   ├── DEPLOYMENT.md
│   └── CI_CD.md
│
├── apps/
│   ├── frontend/                    # Tauri + Next.js desktop UI
│   │   ├── src/
│   │   │   ├── app/                 # Next.js App Router pages
│   │   │   │   ├── layout.tsx       # root layout (sidebar + main)
│   │   │   │   ├── page.tsx         # home view
│   │   │   │   ├── research/
│   │   │   │   │   └── page.tsx     # research form + progress
│   │   │   │   ├── decks/
│   │   │   │   │   ├── page.tsx     # deck list
│   │   │   │   │   └── [id]/
│   │   │   │   │       ├── page.tsx # deck detail (planner)
│   │   │   │   │       └── preview/
│   │   │   │   │           └── page.tsx  # Reveal.js preview
│   │   │   │   └── settings/
│   │   │   │       └── page.tsx     # API keys, theme prefs
│   │   │   ├── components/
│   │   │   │   ├── layout/
│   │   │   │   │   ├── Sidebar.tsx
│   │   │   │   │   ├── TopBar.tsx
│   │   │   │   │   └── CommandPalette.tsx
│   │   │   │   ├── research/
│   │   │   │   │   ├── TopicForm.tsx
│   │   │   │   │   ├── ProviderPicker.tsx
│   │   │   │   │   └── ProgressTracker.tsx
│   │   │   │   ├── planner/
│   │   │   │   │   ├── SlideOutline.tsx
│   │   │   │   │   ├── SlideCard.tsx
│   │   │   │   │   └── DragHandle.tsx
│   │   │   │   ├── preview/
│   │   │   │   │   ├── RevealEmbed.tsx
│   │   │   │   │   └── PresenterControls.tsx
│   │   │   │   └── shared/
│   │   │   │       ├── Button.tsx
│   │   │   │       ├── Input.tsx
│   │   │   │       ├── Select.tsx
│   │   │   │       ├── Toast.tsx
│   │   │   │       └── Skeleton.tsx
│   │   │   ├── lib/
│   │   │   │   ├── api.ts           # HTTP client wrapper
│   │   │   │   ├── ws.ts            # WebSocket client
│   │   │   │   └── utils.ts         # formatters, helpers
│   │   │   ├── stores/
│   │   │   │   ├── appStore.ts      # Zustand global state
│   │   │   │   └── settingsStore.ts # persisted settings
│   │   │   ├── hooks/
│   │   │   │   ├── useResearch.ts   # React Query + WS progress
│   │   │   │   ├── useDeck.ts
│   │   │   │   └── useExport.ts
│   │   │   └── types/
│   │   │       └── index.ts         # TS types (generated from contracts)
│   │   ├── public/
│   │   │   └── reveal.js/           # Bundled Reveal.js assets
│   │   ├── src-tauri/               # Tauri Rust source
│   │   │   ├── src/
│   │   │   │   ├── main.rs          # Tauri entry, spawns backend
│   │   │   │   └── commands.rs      # Tauri IPC commands (if any)
│   │   │   ├── tauri.conf.json      # Tauri config
│   │   │   ├── Cargo.toml
│   │   │   └── build.rs
│   │   ├── next.config.js
│   │   ├── tailwind.config.ts
│   │   ├── tsconfig.json
│   │   ├── package.json
│   │   └── .eslintrc.json
│   │
│   └── backend/                     # FastAPI Python backend
│       ├── app/
│       │   ├── __init__.py
│       │   ├── main.py              # FastAPI app factory
│       │   ├── config.py            # pydantic-settings config
│       │   ├── dependencies.py      # FastAPI dependency injection
│       │   │
│       │   ├── routes/
│       │   │   ├── __init__.py
│       │   │   ├── research.py      # POST/GET /api/v1/research
│       │   │   ├── decks.py         # POST/GET /api/v1/decks
│       │   │   ├── media.py         # GET /api/v1/media/search
│       │   │   ├── export.py        # POST /api/v1/decks/:id/export
│       │   │   └── health.py        # GET /api/v1/health
│       │   │
│       │   ├── models/              # Pydantic v2 models (generated or hand-written)
│       │   │   ├── __init__.py
│       │   │   ├── research.py      # ResearchRunRequest, ResearchRun, ResearchSnapshot
│       │   │   ├── deck.py          # DeckCreateRequest, SlidePlan, Slide, DeckArtifact
│       │   │   ├── media.py         # MediaAsset, VisualSuggestion, VisualSlot
│       │   │   └── common.py        # ApiResponse envelope, error types
│       │   │
│       │   ├── services/
│       │   │   ├── __init__.py
│       │   │   ├── research_service.py   # orchestrates research pipeline
│       │   │   ├── deck_service.py       # orchestrates planning + rendering
│       │   │   ├── media_service.py      # Wikimedia search + download
│       │   │   └── export_service.py     # PDF export via Playwright
│       │   │
│       │   ├── providers/
│       │   │   ├── __init__.py
│       │   │   ├── base.py               # ResearchProvider ABC
│       │   │   ├── registry.py           # ProviderRegistry
│       │   │   ├── openai_provider.py    # OpenAI implementation
│       │   │   ├── claude_provider.py    # stub
│       │   │   └── gemini_provider.py    # stub
│       │   │
│       │   ├── normalizers/
│       │   │   ├── __init__.py
│       │   │   ├── base.py               # BaseNormalizer ABC
│       │   │   └── openai_normalizer.py  # OpenAI → ResearchSnapshot
│       │   │
│       │   ├── planner/
│       │   │   ├── __init__.py
│       │   │   ├── slide_planner.py      # LLM-assisted slide planning
│       │   │   └── layout_engine.py      # layout assignment logic
│       │   │
│       │   ├── renderer/
│       │   │   ├── __init__.py
│       │   │   ├── reveal_renderer.py    # SlidePlan → HTML
│       │   │   └── templates/
│       │   │       ├── base.html         # Reveal.js boilerplate
│       │   │       ├── slide_title.html
│       │   │       ├── slide_content.html
│       │   │       ├── slide_two_col.html
│       │   │       ├── slide_media.html
│       │   │       ├── slide_timeline.html
│       │   │       └── slide_bibliography.html
│       │   │
│       │   ├── export/
│       │   │   ├── __init__.py
│       │   │   └── pdf_exporter.py       # Playwright headless → PDF
│       │   │
│       │   ├── db/
│       │   │   ├── __init__.py
│       │   │   ├── engine.py             # async SQLAlchemy engine
│       │   │   ├── models.py             # SQLAlchemy ORM models
│       │   │   ├── repository.py         # CRUD operations
│       │   │   └── migrations/
│       │   │       ├── env.py            # Alembic env
│       │   │       └── versions/         # migration scripts
│       │   │
│       │   ├── ws/
│       │   │   ├── __init__.py
│       │   │   └── progress.py           # WebSocket progress manager
│       │   │
│       │   └── utils/
│       │       ├── __init__.py
│       │       ├── ids.py                # ULID generation with prefixes
│       │       ├── paths.py              # DATA_DIR path helpers
│       │       └── secrets.py            # macOS Keychain wrapper
│       │
│       ├── prompts/
│       │   ├── research_system.txt       # research system prompt
│       │   ├── research_user.txt         # research user prompt template
│       │   ├── planner_system.txt        # slide planning system prompt
│       │   └── planner_user.txt          # slide planning user prompt template
│       │
│       ├── tests/
│       │   ├── conftest.py
│       │   ├── fixtures/
│       │   │   ├── openai_response.json
│       │   │   ├── research_snapshot.json
│       │   │   └── slide_plan.json
│       │   ├── unit/
│       │   │   ├── test_normalizer.py
│       │   │   ├── test_planner.py
│       │   │   ├── test_renderer.py
│       │   │   └── test_ids.py
│       │   └── integration/
│       │       ├── test_research_pipeline.py
│       │       └── test_export_pipeline.py
│       │
│       ├── pyproject.toml
│       ├── alembic.ini
│       └── Dockerfile
│
├── shared/
│   ├── contracts/                   # canonical schemas (source of truth)
│   │   ├── research-run-request.json
│   │   ├── research-snapshot.json
│   │   ├── slide-plan.json
│   │   ├── deck-artifact.json
│   │   ├── media-asset.json
│   │   ├── types.ts                 # generated TS types
│   │   └── types.py                 # generated Python types
│   ├── prompts/                     # shared prompt fragments (if needed)
│   └── themes/
│       ├── minimal-classic.json
│       ├── modern-dark.json
│       ├── modern-light.json
│       ├── corporate.json
│       └── academic.json
│
├── infra/
│   ├── docker/
│   │   └── backend.Dockerfile       # alt location for Dockerfile
│   ├── ci/
│   │   └── lint.sh                  # CI helper scripts
│   └── dokploy/
│       └── README.md                # Dokploy deployment notes
│
├── data/                            # LOCAL RUNTIME (gitignored)
│   ├── deck-me.db
│   ├── research/
│   ├── decks/
│   ├── media/
│   ├── exports/
│   └── logs/
│
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
│
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Makefile
├── LICENSE
└── README.md
```

---

## 2) Scaffold Commands (In Order)

Execute these from the repo root. Each step is idempotent — safe to re-run.

### Step 1: Create the directory skeleton
```bash
# Core app directories
mkdir -p apps/frontend/src/{app/{research,decks/\[id\]/preview,settings},components/{layout,research,planner,preview,shared},lib,stores,hooks,types}
mkdir -p apps/frontend/public/reveal.js
mkdir -p apps/frontend/src-tauri/src

# Backend directories
mkdir -p apps/backend/app/{routes,models,services,providers,normalizers,planner,renderer/templates,export,db/migrations/versions,ws,utils}
mkdir -p apps/backend/prompts
mkdir -p apps/backend/tests/{fixtures,unit,integration}

# Shared
mkdir -p shared/{contracts,prompts,themes}

# Infra
mkdir -p infra/{docker,ci,dokploy}

# Runtime data (gitignored)
mkdir -p data/{research,decks,media,exports,logs}

# GitHub
mkdir -p .github/workflows
```

### Step 2: Initialize Python backend
```bash
cd apps/backend

# Create pyproject.toml (see content below)
# Initialize virtual environment
uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"

# Initialize Alembic
alembic init app/db/migrations
```

### Step 3: Initialize Next.js frontend
```bash
cd apps/frontend

# Create Next.js project
pnpm create next-app . --typescript --tailwind --eslint --app --src-dir --import-alias "@/*" --no-git

# Install additional dependencies
pnpm add zustand @tanstack/react-query @radix-ui/react-dialog @radix-ui/react-dropdown-menu @radix-ui/react-toast
pnpm add -D @types/node vitest @testing-library/react
```

### Step 4: Initialize Tauri
```bash
cd apps/frontend

# Install Tauri CLI
pnpm add -D @tauri-apps/cli@next
pnpm add @tauri-apps/api@next

# Initialize Tauri (creates src-tauri/)
pnpm tauri init
```

### Step 5: Create theme files
```bash
cd shared/themes

# Create each theme JSON (see agent 06 for full specs)
# minimal-classic.json, modern-dark.json, etc.
```

---

## 3) Key File Contents

### `apps/backend/pyproject.toml`
```toml
[project]
name = "deck-me-backend"
version = "0.1.0"
description = "Deck-Me AI research & presentation backend"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "pydantic>=2.6",
    "pydantic-settings>=2.2",
    "sqlalchemy[asyncio]>=2.0",
    "aiosqlite>=0.20",
    "alembic>=1.13",
    "httpx>=0.27",
    "openai>=1.40",
    "langchain-core>=0.3",
    "langchain-openai>=0.2",
    "langgraph>=0.2",
    "structlog>=24.1",
    "playwright>=1.44",
    "python-ulid>=2.7",
    "keyring>=25.0",
    "websockets>=12.0",
    "jinja2>=3.1",
    "python-multipart>=0.0.9",
]

[project.optional-dependencies]
dev = [
    "ruff>=0.5",
    "mypy>=1.10",
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-cov>=5.0",
    "httpx",  # for TestClient
    "factory-boy>=3.3",
]

[tool.ruff]
target-version = "py311"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "N", "W", "UP", "B", "SIM"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.mypy]
python_version = "3.11"
strict = true
plugins = ["pydantic.mypy"]
```

### `apps/frontend/package.json` (key fields)
```json
{
  "name": "deck-me-frontend",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "next dev --port 3000",
    "build": "next build",
    "start": "next start",
    "lint": "next lint",
    "test": "vitest run",
    "test:watch": "vitest",
    "tauri": "tauri",
    "tauri:dev": "tauri dev",
    "tauri:build": "tauri build"
  }
}
```

### `apps/backend/app/__init__.py`
```python
"""Deck-Me Backend — AI research & presentation engine."""
```

### `apps/backend/app/main.py` (skeleton)
```python
"""FastAPI application factory."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes import research, decks, media, export, health
from app.db.engine import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown lifecycle."""
    await init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Deck-Me API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["tauri://localhost", "http://localhost:3000"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api/v1", tags=["health"])
    app.include_router(research.router, prefix="/api/v1", tags=["research"])
    app.include_router(decks.router, prefix="/api/v1", tags=["decks"])
    app.include_router(media.router, prefix="/api/v1", tags=["media"])
    app.include_router(export.router, prefix="/api/v1", tags=["export"])

    return app


app = create_app()
```

---

## 4) Verification Checklist

After scaffolding, verify these pass:

| Check                                             | Command                                      |
|---------------------------------------------------|----------------------------------------------|
| Backend starts                                    | `cd apps/backend && uv run uvicorn app.main:app` |
| Health endpoint responds                          | `curl http://127.0.0.1:8000/api/v1/health`   |
| Frontend dev server starts                        | `cd apps/frontend && pnpm dev`               |
| Tauri dev window opens                            | `cd apps/frontend && pnpm tauri dev`         |
| Ruff passes                                       | `cd apps/backend && ruff check .`            |
| ESLint passes                                     | `cd apps/frontend && pnpm lint`              |
| Python tests pass                                 | `cd apps/backend && pytest`                  |
| Frontend tests pass                               | `cd apps/frontend && pnpm test`              |
| data/ directory is gitignored                     | `git status` shows no data/ files            |
| .env is gitignored                                | `git status` shows no .env                   |
