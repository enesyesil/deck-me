# 00 — Master Architecture

> Canonical architecture reference for the Deck-Me application.  
> Every agent, every contributor, every CI check must respect this document.

---

## 1) What Is Deck-Me?

Deck-Me is a **macOS-native desktop application** that:
1. Accepts a research topic from the user (with audience, tone, and scope controls)
2. Delegates to an LLM provider (OpenAI today; Claude and Gemini prepared but deferred)
3. Normalizes the research output into a provider-agnostic `ResearchSnapshot`
4. Plans a visual-first slide deck (`SlidePlan`) with layout, media, and narrative
5. Fetches Creative-Commons-licensed media from Wikimedia Commons
6. Renders a Reveal.js HTML presentation for live preview
7. Exports to PDF (and optionally PPTX in the future)

**All processing happens locally** on the user's machine. There is no cloud backend, no user accounts, no telemetry.

---

## 2) High-Level System Diagram

```
┌──────────────────────────────────────────────────────────────────────┐
│                     Desktop Shell (macOS)                            │
│               Tauri 2.x  +  Next.js 14 (App Router)                │
│                                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │  Home    │  │ Research │  │ Planner  │  │ Preview  │  Settings  │
│  │  View    │  │  View    │  │  View    │  │  View    │  & Export  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │
│         │              │             │            │                   │
│         └──────────────┴─────────────┴────────────┘                  │
│                              │                                       │
│                    HTTP REST (localhost:8000)                         │
│                    WebSocket (localhost:8000/ws)                      │
└──────────────────────────────┬───────────────────────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────────────┐
│                     Backend (FastAPI 0.115+)                         │
│                     Python 3.11 · uvicorn · async                    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐ │
│  │  Routes Layer (apps/backend/routes/)                            │ │
│  │  POST /api/v1/research  ·  GET /api/v1/research/:id            │ │
│  │  POST /api/v1/decks     ·  GET /api/v1/decks/:id               │ │
│  │  POST /api/v1/decks/:id/render  ·  POST /api/v1/decks/:id/export││
│  │  GET  /api/v1/media/search  ·  GET /api/v1/health              │ │
│  └──────────────────────────────┬──────────────────────────────────┘ │
│                                 │                                    │
│  ┌──────────┐  ┌──────────────┐│┌──────────┐  ┌───────────────────┐ │
│  │ Provider │  │ Normalizer   │││ Planner  │  │ Renderer          │ │
│  │ Adapters │→ │              │││          │→ │ (Reveal.js HTML)  │ │
│  │ (OpenAI) │  │ → Snapshot   │││ → Plan   │  │ → preview.html    │ │
│  └──────────┘  └──────────────┘│└──────────┘  └───────────────────┘ │
│                                │                                     │
│  ┌──────────┐  ┌──────────────┐│                                    │
│  │ Wikimedia│  │ PDF Exporter ││                                    │
│  │ Fetcher  │  │ (Playwright) ││                                    │
│  └──────────┘  └──────────────┘│                                    │
└──────────────────────────────┬─┘                                    │
                               │                                       │
┌──────────────────────────────▼───────────────────────────────────────┐
│                      Storage Layer                                   │
│                                                                      │
│   SQLite 3.45+  (via SQLAlchemy 2.0 async)                          │
│   Location: DATA_DIR/deck-me.db                                     │
│                                                                      │
│   Filesystem:                                                        │
│   DATA_DIR/                                                          │
│   ├── research/<rs_id>/snapshot.json, report.md, raw_trace.json     │
│   ├── decks/<dk_id>/preview.html, slides/                           │
│   ├── media/<ma_id>.<ext>                                           │
│   ├── exports/<dk_id>/deck.pdf                                      │
│   └── logs/                                                          │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 3) Architecture Layers (Detailed)

### Layer 0 — Desktop Shell
| Aspect          | Decision                                             |
|-----------------|------------------------------------------------------|
| Framework       | **Tauri 2.x** (Rust-based, native WebView, ~5 MB)   |
| UI              | **Next.js 14** (App Router, RSC for layout)          |
| State           | Zustand (global) + React Query (server state)        |
| Styling         | Tailwind CSS 3.4 + Radix UI primitives              |
| IPC             | HTTP to `localhost:8000` + WS for progress           |
| Build target    | macOS 13+ (Ventura), `aarch64-apple-darwin`          |

### Layer 1 — Backend API
| Aspect          | Decision                                             |
|-----------------|------------------------------------------------------|
| Framework       | **FastAPI 0.115+** with Pydantic v2                  |
| Server          | uvicorn 0.30+, async, single-worker for local use    |
| Bind address    | `127.0.0.1:8000` (NEVER `0.0.0.0`)                  |
| Auth            | None (single-user local app)                         |
| CORS            | Allow `tauri://localhost` and `http://localhost:3000` |
| Logging         | structlog, JSON lines, file rotation                 |
| Error format    | `{ "ok": false, "error": { "code", "message" } }`   |

### Layer 2 — Research System
| Aspect          | Decision                                             |
|-----------------|------------------------------------------------------|
| Interface       | `ResearchProvider` ABC in `apps/backend/providers/`  |
| Active provider | OpenAI (`gpt-4o`, `gpt-4o-mini`)                    |
| Future          | Claude, Gemini (stubs exist, not wired)              |
| Orchestration   | LangGraph state machine (optional, can be bypassed)  |
| Output          | Always `ResearchSnapshot` (canonical)                |
| Normalization   | `apps/backend/normalizers/openai_normalizer.py`      |

### Layer 3 — Slide Planning
| Aspect          | Decision                                             |
|-----------------|------------------------------------------------------|
| Planner         | LLM-assisted (uses same provider as research)        |
| Input           | `ResearchSnapshot` + `DeckCreateRequest`             |
| Output          | `SlidePlan` with typed `Slide[]`                     |
| Layout system   | 6 canonical layouts (see agent 06)                   |
| Visual density  | Configurable: `high | med | low`                    |

### Layer 4 — Media
| Aspect          | Decision                                             |
|-----------------|------------------------------------------------------|
| Source          | Wikimedia Commons REST API                            |
| Licenses       | CC0, CC-BY, CC-BY-SA only (auto-filter)              |
| Cache           | `DATA_DIR/media/<ma_id>.<ext>`, 7-day TTL           |
| Attribution     | Stored in `MediaAsset.attributionText`, rendered in deck |

### Layer 5 — Rendering
| Aspect          | Decision                                             |
|-----------------|------------------------------------------------------|
| Engine          | Reveal.js 5.x, bundled locally                      |
| Output          | Self-contained `preview.html` + assets directory     |
| Themes          | JSON token files → CSS variables                     |
| Preview         | Embedded WebView in Tauri shell                      |

### Layer 6 — Export
| Aspect          | Decision                                             |
|-----------------|------------------------------------------------------|
| PDF             | Playwright headless Chromium → print-to-PDF          |
| PPTX            | Deferred (stub only)                                 |
| Output          | `DATA_DIR/exports/<dk_id>/deck.pdf`                  |

---

## 4) Data Flow (End-to-End)

```
User types topic
       │
       ▼
[1] Frontend sends POST /api/v1/research
    Body: ResearchRunRequest { topic, audience, tone, scope, provider, outputPrefs }
       │
       ▼
[2] Backend creates ResearchRun (status: "queued")
    Returns rr_<ulid>, starts async task
       │
       ▼
[3] Provider adapter calls LLM API
    OpenAI: structured output via response_format or function calling
    Progress updates via WebSocket /ws/progress
       │
       ▼
[4] Normalizer converts raw output → ResearchSnapshot
    Sections, citations, visual suggestions extracted
    Saved: DATA_DIR/research/<rs_id>/snapshot.json + report.md
    ResearchRun.status → "done"
       │
       ▼
[5] Frontend sends POST /api/v1/decks
    Body: DeckCreateRequest { researchSnapshotId, themeId, options }
       │
       ▼
[6] Planner LLM generates SlidePlan from snapshot
    Assigns layouts, generates visual queries, speaker notes
       │
       ▼
[7] Media fetcher resolves VisualSlot[] → MediaAsset[]
    Downloads from Wikimedia, caches locally
       │
       ▼
[8] Renderer assembles Reveal.js HTML
    Injects theme CSS, media, slide content
    Saves: DATA_DIR/decks/<dk_id>/preview.html
       │
       ▼
[9] Frontend loads preview in WebView (Tauri)
    User can present, edit, re-generate
       │
       ▼
[10] User triggers POST /api/v1/decks/:id/export
     Playwright screenshots each slide → PDF
     Saves: DATA_DIR/exports/<dk_id>/deck.pdf
```

---

## 5) Key Principles (Binding)

### P1: Local-First
- Backend MUST bind to `127.0.0.1` only
- All data lives in `DATA_DIR` (default: `~/.deck-me/` or `./data/` in dev)
- No cloud services except LLM API calls and Wikimedia downloads
- App must function offline after initial research (cached data)

### P2: Provider Isolation
- Provider-specific types NEVER leak past the adapter boundary
- The rest of the system only sees canonical contracts (`ResearchSnapshot`, etc.)
- Swapping providers requires ZERO changes outside `apps/backend/providers/`

### P3: Visual-First Planning
- Slide planning always considers layout and media from the start
- `VisualSuggestion` objects are generated during research, not after
- Media queries are first-class citizens in `ResearchSection`

### P4: Crash Resilience
- Malformed LLM output MUST NOT crash the pipeline
- Normalizer returns `warnings[]` instead of throwing
- Every async task has timeout + cancellation support
- Failed media downloads produce placeholder slides, not errors

### P5: Single Source of Truth
- Data models: `agents/00_data_model_contracts.md` and `shared/contracts/`
- Repo structure: `agents/00_repo_conventions.md`
- Architecture: this file

---

## 6) Technology Stack (Pinned Versions)

### Backend (Python)
| Package             | Version   | Purpose                    |
|---------------------|-----------|----------------------------|
| python              | 3.11+     | Runtime                    |
| fastapi             | ≥0.115    | HTTP framework             |
| uvicorn             | ≥0.30     | ASGI server                |
| pydantic            | ≥2.6      | Validation + serialization |
| sqlalchemy          | ≥2.0      | ORM (async)                |
| aiosqlite           | ≥0.20     | Async SQLite driver        |
| alembic             | ≥1.13     | Migrations                 |
| httpx               | ≥0.27     | Async HTTP client          |
| openai              | ≥1.40     | OpenAI SDK                 |
| langchain-core      | ≥0.3      | Prompt templates, parsers  |
| langgraph           | ≥0.2      | Research orchestration     |
| structlog           | ≥24.1     | Structured logging         |
| playwright          | ≥1.44     | PDF export                 |
| python-ulid         | ≥2.7      | ULID generation            |
| keyring             | ≥25.0     | macOS Keychain access      |
| ruff                | ≥0.5      | Lint + format              |
| pytest              | ≥8.0      | Testing                    |
| pytest-asyncio      | ≥0.23     | Async test support         |

### Frontend (Node/TypeScript)
| Package             | Version   | Purpose                    |
|---------------------|-----------|----------------------------|
| node                | 20 LTS    | Runtime                    |
| next                | 14.x      | React framework            |
| react               | 18.x      | UI library                 |
| typescript          | 5.4+      | Type safety                |
| zustand             | 4.x       | State management           |
| @tanstack/react-query| 5.x     | Server state               |
| tailwindcss         | 3.4       | Styling                    |
| @radix-ui/*         | latest    | Accessible primitives      |
| reveal.js           | 5.x       | Slide rendering            |
| eslint              | 8.x       | Lint                       |
| vitest              | 1.x       | Unit tests                 |
| playwright          | 1.44      | E2E tests                  |

### Desktop
| Package             | Version   | Purpose                    |
|---------------------|-----------|----------------------------|
| @tauri-apps/cli     | 2.x       | Tauri build tooling        |
| @tauri-apps/api     | 2.x       | Tauri JS bridge            |
| rust                | 1.77+     | Tauri core                 |

---

## 7) Deployment Topology

### Development (Local)
```
Terminal 1:  cd apps/backend && uv run uvicorn app.main:app --port 8000 --reload
Terminal 2:  cd apps/frontend && pnpm tauri dev
```
Both processes run on `localhost`. Frontend WebView calls backend at `http://127.0.0.1:8000`.

### Production (macOS App)
```
DeckMe.app/
├── Contents/
│   ├── MacOS/deck-me          # Tauri binary (starts backend + WebView)
│   ├── Resources/
│   │   ├── backend/           # Bundled Python backend (PyInstaller or embedded)
│   │   └── frontend/          # Static Next.js export
│   └── Info.plist
```
The Tauri binary spawns the backend as a child process, then opens the WebView.

### Docker (Development/CI Only)
```yaml
# docker-compose.yml — backend only, for testing
services:
  backend:
    build: ./apps/backend
    ports: ["8000:8000"]
    volumes: ["./data:/data"]
```

---

## 8) Cross-References

| Topic                    | Agent File                                    |
|--------------------------|-----------------------------------------------|
| Repo structure & rules   | `agents/00_repo_conventions.md`               |
| Data model contracts     | `agents/00_data_model_contracts.md`           |
| Monorepo scaffold        | `agents/01_monorepo_scaffold.md`              |
| Local dev workflow       | `agents/01_local_dev_workflow.md`             |
| Desktop UI shell         | `agents/02_desktop_ui_shell.md`               |
| Backend skeleton         | `agents/03_backend_fastapi_skeleton.md`       |
| Storage layer            | `agents/03_storage_sqlite_filesystem.md`      |
| Research providers       | `agents/04_*.md`                              |
| Normalization            | `agents/05_*.md`                              |
| Slide planning           | `agents/06_*.md`                              |
| Media fetching           | `agents/07_*.md`                              |
| Rendering                | `agents/08_*.md`                              |
| Export                   | `agents/09_*.md`                              |
| API contracts            | `agents/10_*.md`                              |
| Security                 | `agents/11_*.md`                              |
| DevOps                   | `agents/12_*.md`                              |
| Testing                  | `agents/13_*.md`                              |
