# Repo Conventions — Slide Builder (Monorepo)

## Purpose
Define repo structure, naming, tooling, standards, and “rules of the road” so:
- multiple AI agents can work without stepping on each other
- future contributors don’t guess where code lives
- CI/CD stays predictable
- multi-provider research remains clean (no vendor leakage)

This doc is binding. If a change is needed, update this file AND `agents/00_data_model_contracts.md` when contracts change.

---

## 1) Monorepo Layout (Hard Requirement)

### Root structure
/
├── agents/                      # AI agent plans (source-of-truth execution guides)
├── docs/                        # human-readable documentation
├── apps/
│   ├── frontend/                # Tauri + Next.js desktop UI
│   └── backend/                 # FastAPI research/deck engine API
├── shared/
│   ├── contracts/               # shared type definitions (JSON schema + TS + Python)
│   ├── prompts/                 # prompt templates (research + slide planning)
│   └── themes/                  # theme/layout tokens shared by planner/renderer
├── infra/
│   ├── docker/                  # Dockerfiles, compose fragments
│   ├── ci/                      # CI helper scripts
│   └── dokploy/                 # dokploy notes, deploy manifests
├── data/                        # local runtime artifacts (gitignored)
├── .github/workflows/           # CI workflows
├── .env.example
├── README.md
└── LICENSE

### Notes
- `data/` is runtime output (sqlite db, media cache, generated decks). MUST be gitignored.
- `shared/contracts/` is the ONLY place where canonical schemas live.
- `apps/frontend` should not contain business logic that belongs in backend.
- `apps/backend` should not include UI rendering except serving preview HTML.

---

## 2) Naming Conventions

### Files & directories
- Use `kebab-case` for directories and markdown docs:
  - `agents/00_repo_conventions.md`
  - `shared/themes/minimal-classic/`
- Use `snake_case.py` for Python files
- Use `camelCase.ts` for TS util files; React components `PascalCase.tsx`

### Identifiers
- Research IDs: `rs_<ulid>`
- Deck IDs: `dk_<ulid>`
- Slide IDs: `sl_<ulid>`
- Media IDs: `md_<ulid>`

Use ULID for sortable IDs.

---

## 3) Dependency Policy (Critical)

### Core rule
The core pipeline depends on YOUR contracts, not vendor SDK types, not LangChain types.

### Allowed dependency usage
- Provider adapters can use:
  - OpenAI SDK
  - Anthropic SDK
  - Google SDK
  - LangChain/LangGraph (optional)
- But they MUST return canonical `ResearchSnapshot`.

### Forbidden
- `SlidePlanner` importing LangChain classes
- `Renderer` reading raw provider output directly
- UI code storing provider-specific artifacts as primary data

### Why
This prevents rewrites when vendors change tools/models.

---

## 4) Tooling & Package Management

### Node / frontend
- Use `pnpm` (preferred) OR `npm` consistently. Pick one and lock it.
- Recommended: pnpm + workspace support.

### Python / backend
- Use `uv` or `poetry` (pick one). Recommended: `uv` for speed.
- Python version: 3.11+

### Formatting & lint
Frontend:
- ESLint + Prettier
Backend:
- ruff (lint+format) preferred
- mypy optional later

---

## 5) Environment Configuration

### Root `.env.example`
Contains only placeholders, never real keys.

Keys:
- `OPENAI_API_KEY=`
- `ANTHROPIC_API_KEY=` (future)
- `GOOGLE_API_KEY=` (future)
- `BACKEND_PORT=8000`
- `DATA_DIR=./data`

### Local storage
- Desktop app stores config in local settings
- Backend reads env + local config file path passed by UI

Rule:
- Never print keys in logs
- Never commit `.env`

---

## 6) API Contract Source of Truth

### Canonical types
Stored in:
- `shared/contracts/*.json` (JSON Schema)
Generate:
- `shared/contracts/types.ts`
- `shared/contracts/types.py`

Rule:
- If any API request/response changes, update JSON schema FIRST.

---

## 7) Logging & Error Handling Conventions

### Backend
- Structured logs (JSON)
- Always include:
  - requestId
  - researchId / deckId when relevant
  - durationMs
  - status

### Frontend
- No noisy logs
- User-facing errors must be human-readable:
  - “Backend not running”
  - “Research failed: <message>”
- Show actionable next steps

---

## 8) Git Workflow & Branching

### Branches
- `main` = stable
- `dev` = integration (optional)
- feature branches:
  - `feat/research-provider-interface`
  - `feat/pdf-export`

### Commit style
- `feat: ...`
- `fix: ...`
- `chore: ...`
- `docs: ...`

---

## 9) CI/CD Expectations

### CI must run
- frontend lint + typecheck
- backend lint + unit tests
- build backend docker image
- build Tauri app artifacts (release workflow)

### Release workflow
- tag-based release `vX.Y.Z`
- create GitHub release artifacts (macOS .dmg/.app)
- optional push backend image to GHCR

---

## 10) “No Confusion” Agent Rules
When an AI agent edits code:
1) Do not change contracts casually
2) Keep provider-specific logic inside `apps/backend/providers/`
3) Keep normalization inside `apps/backend/normalizers/`
4) Keep slide planning inside `apps/backend/planner/`
5) Keep rendering inside `apps/backend/renderer/`
6) Keep exports inside `apps/backend/export/`
7) If you must add a dependency, document it in `docs/DECISIONS.md`

---

## 11) Definition of Done (DoD)
A component is “done” only if:
- It matches contracts
- It has minimal tests or at least a manual checklist documented
- It does not leak provider objects past adapters
- It runs locally end-to-end (or stubbed cleanly)

---

## 12) Quick Commands (to be implemented later)
Frontend:
- `pnpm -C apps/frontend dev`
- `pnpm -C apps/frontend tauri dev`

Backend:
- `uv run uvicorn app.main:app --port 8000 --reload`

Root:
- `docker compose up --build`

(These commands must match actual scripts once created.)
