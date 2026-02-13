# 01 — Local Dev Workflow

> Step-by-step instructions for running Deck-Me locally during development.  
> Covers prerequisites, installation, startup, common tasks, and troubleshooting.

---

## 1) Prerequisites

### Required Software
| Tool     | Version   | Install Command                           | Verify                   |
|----------|-----------|-------------------------------------------|--------------------------|
| macOS    | 13+       | —                                         | `sw_vers`                |
| Xcode CLI| latest    | `xcode-select --install`                  | `xcode-select -p`        |
| Rust     | 1.77+     | `curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh` | `rustc --version` |
| Python   | 3.11+     | `brew install python@3.11` or `pyenv install 3.11` | `python3 --version` |
| uv       | latest    | `curl -LsSf https://astral.sh/uv/install.sh | sh` | `uv --version`      |
| Node.js  | 20 LTS    | `brew install node@20` or `nvm install 20`| `node --version`         |
| pnpm     | 9+        | `npm install -g pnpm`                     | `pnpm --version`         |
| Docker   | 25+       | Docker Desktop for Mac                    | `docker --version`       |

### Optional
| Tool        | Purpose                          | Install                |
|-------------|----------------------------------|------------------------|
| Playwright  | PDF export (auto-installs)       | `playwright install chromium` |
| jq          | JSON debugging in terminal       | `brew install jq`      |

---

## 2) First-Time Setup

### Step 1: Clone
```bash
git clone https://github.com/<org>/deck-me.git
cd deck-me
```

### Step 2: Environment file
```bash
cp .env.example .env
# Edit .env to set DATA_DIR (default: ./data for development)
# API keys are NOT stored here — see Step 4
```

### Step 3: Install dependencies
```bash
# Backend
cd apps/backend
uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
cd ../..

# Frontend
cd apps/frontend
pnpm install
cd ../..
```

### Step 4: Store API keys in macOS Keychain
```bash
# Interactive — prompts for key
cd apps/backend
python3 -c "
import keyring
key = input('Enter your OpenAI API key: ')
keyring.set_password('deck-me', 'openai_api_key', key)
print('✅ Stored in macOS Keychain')
"
cd ../..
```

### Step 5: Initialize database
```bash
cd apps/backend
source .venv/bin/activate
alembic upgrade head
cd ../..
# Creates data/deck-me.db
```

### Step 6: Install Playwright (for PDF export)
```bash
cd apps/backend
source .venv/bin/activate
playwright install chromium
cd ../..
```

---

## 3) Daily Development

### Option A: Run Backend + Frontend separately (recommended)

**Terminal 1 — Backend:**
```bash
cd apps/backend
source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- Hot-reload on Python file changes
- API docs at `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/v1/health`

**Terminal 2 — Frontend:**
```bash
cd apps/frontend
pnpm dev
```
- Next.js dev server at `http://localhost:3000`
- Hot module replacement (HMR) active

**Terminal 3 — Tauri (optional, for native window):**
```bash
cd apps/frontend
pnpm tauri dev
```
- Opens native macOS window with embedded WebView
- Requires backend already running

### Option B: Docker (backend only)
```bash
docker compose up -d
# Backend available at http://127.0.0.1:8000
# Then run frontend separately: cd apps/frontend && pnpm dev
```

---

## 4) Common Development Tasks

### Run all tests
```bash
# Backend
cd apps/backend && pytest -v --cov

# Frontend
cd apps/frontend && pnpm test

# Both (from root)
make test
```

### Lint everything
```bash
# Backend
cd apps/backend && ruff check . && ruff format --check .

# Frontend
cd apps/frontend && pnpm lint

# Both (from root)
make lint
```

### Create a database migration
```bash
cd apps/backend
source .venv/bin/activate
alembic revision --autogenerate -m "add_new_field"
alembic upgrade head
```

### Reset database
```bash
rm -f data/deck-me.db
cd apps/backend && alembic upgrade head
```

### Clear media cache
```bash
rm -rf data/media/*
```

### Update dependencies
```bash
# Backend
cd apps/backend && uv pip compile pyproject.toml -o requirements.lock

# Frontend
cd apps/frontend && pnpm update
```

---

## 5) Port Map

| Service            | Port  | Bind Address    | URL                                   |
|--------------------|-------|-----------------|---------------------------------------|
| FastAPI backend    | 8000  | 127.0.0.1       | `http://127.0.0.1:8000`              |
| Next.js dev server | 3000  | localhost        | `http://localhost:3000`               |
| Tauri WebView      | 3000  | tauri://localhost| (embedded, no direct URL)             |
| WebSocket progress | 8000  | 127.0.0.1       | `ws://127.0.0.1:8000/ws/progress`    |

---

## 6) Environment Variables

```bash
# .env (development defaults)
DECK_ME_ENV=development
DATA_DIR=./data                     # relative to repo root
BACKEND_HOST=127.0.0.1
BACKEND_PORT=8000
BACKEND_LOG_LEVEL=debug
DEFAULT_PROVIDER=openai
DEFAULT_DEPTH=standard
DEFAULT_MAX_SECTIONS=8
WIKIMEDIA_USER_AGENT=DeckMe/0.1.0-dev (https://github.com/<org>/deck-me)
MEDIA_CACHE_DAYS=7
```

**NOT in .env** (stored in macOS Keychain):
- `openai_api_key`
- `anthropic_api_key` (future)
- `google_api_key` (future)

---

## 7) Troubleshooting

### Backend won't start
| Error                                    | Fix                                      |
|------------------------------------------|------------------------------------------|
| `ModuleNotFoundError`                    | `uv pip install -e ".[dev]"`             |
| `sqlite3.OperationalError: no such table`| `alembic upgrade head`                   |
| Port 8000 in use                         | `lsof -i :8000` then `kill <PID>`       |
| `KeyringError`                           | Ensure macOS Keychain is unlocked        |

### Frontend won't start
| Error                                    | Fix                                      |
|------------------------------------------|------------------------------------------|
| `Module not found`                       | `pnpm install`                           |
| Port 3000 in use                         | `lsof -i :3000` then `kill <PID>`       |
| Tauri build fails                        | `rustup update && xcode-select --install`|

### Research fails
| Error                                    | Fix                                      |
|------------------------------------------|------------------------------------------|
| `401 Unauthorized` from OpenAI           | Re-store API key: `make setup-keys`      |
| `429 Rate Limited`                       | Wait 60s, or switch to `gpt-4o-mini`    |
| Timeout                                  | Check network; increase `maxSeconds`     |

### Media not loading
| Error                                    | Fix                                      |
|------------------------------------------|------------------------------------------|
| Wikimedia 429                            | Reduce concurrent requests, wait 60s     |
| Missing User-Agent                       | Set `WIKIMEDIA_USER_AGENT` in `.env`     |
| Images not rendering in preview          | Check `data/media/` permissions          |
