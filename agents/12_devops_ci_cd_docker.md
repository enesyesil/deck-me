# 12 — DevOps: CI/CD, Docker & Distribution

> CI/CD pipelines, Docker setup, and macOS app distribution.

---

## 1) CI Pipeline (`.github/workflows/ci.yml`)

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install uv
        run: curl -LsSf https://astral.sh/uv/install.sh | sh

      - name: Install dependencies
        run: |
          cd apps/backend
          uv venv .venv
          source .venv/bin/activate
          uv pip install -e ".[dev]"

      - name: Lint (ruff)
        run: |
          cd apps/backend
          source .venv/bin/activate
          ruff check .
          ruff format --check .

      - name: Type check (mypy)
        run: |
          cd apps/backend
          source .venv/bin/activate
          mypy app/

      - name: Unit tests
        run: |
          cd apps/backend
          source .venv/bin/activate
          pytest tests/unit -v --cov=app --cov-report=xml

      - name: Security audit
        run: |
          cd apps/backend
          source .venv/bin/activate
          pip install pip-audit
          pip-audit

  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: pnpm/action-setup@v4
        with:
          version: 9

      - uses: actions/setup-node@v4
        with:
          node-version: "20"
          cache: pnpm
          cache-dependency-path: apps/frontend/pnpm-lock.yaml

      - name: Install dependencies
        run: cd apps/frontend && pnpm install --frozen-lockfile

      - name: Lint
        run: cd apps/frontend && pnpm lint

      - name: Build
        run: cd apps/frontend && pnpm build

      - name: Test
        run: cd apps/frontend && pnpm test

      - name: Security audit
        run: cd apps/frontend && pnpm audit --audit-level=high
```

---

## 2) Release Pipeline (`.github/workflows/release.yml`)

```yaml
name: Release
on:
  push:
    tags: ["v*"]

permissions:
  contents: write

jobs:
  build-macos:
    runs-on: macos-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - uses: pnpm/action-setup@v4
        with:
          version: 9

      - uses: actions/setup-node@v4
        with:
          node-version: "20"

      - name: Install Rust
        uses: dtolnay/rust-toolchain@stable

      - name: Install frontend deps
        run: cd apps/frontend && pnpm install --frozen-lockfile

      - name: Install backend deps
        run: |
          cd apps/backend
          python -m venv .venv
          source .venv/bin/activate
          pip install -e .

      - name: Build Tauri app
        uses: tauri-apps/tauri-action@v0
        with:
          projectPath: apps/frontend
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}

      - name: Upload artifacts
        uses: actions/upload-artifact@v4
        with:
          name: deck-me-macos
          path: |
            apps/frontend/src-tauri/target/release/bundle/dmg/*.dmg
            apps/frontend/src-tauri/target/release/bundle/macos/*.app
```

---

## 3) Docker Compose (`docker-compose.yml`)

```yaml
version: "3.9"

services:
  backend:
    build:
      context: apps/backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    volumes:
      - ./data:/data
    environment:
      - DECK_ME_ENV=development
      - DATA_DIR=/data
      - BACKEND_HOST=0.0.0.0
      - BACKEND_PORT=8000
    restart: unless-stopped
```

### Usage
```bash
# Start
docker compose up -d

# Rebuild
docker compose build --no-cache

# Logs
docker compose logs -f backend

# Stop
docker compose down
```

---

## 4) Makefile

```makefile
.PHONY: dev test lint clean setup

# ─── Setup ──────────────────────────────────
setup:
	cd apps/backend && uv venv .venv && source .venv/bin/activate && uv pip install -e ".[dev]"
	cd apps/frontend && pnpm install

setup-keys:
	cd apps/backend && python3 -c "from app.utils.secrets import set_api_key; import getpass; set_api_key('openai', getpass.getpass('OpenAI key: '))"

# ─── Development ────────────────────────────
dev-backend:
	cd apps/backend && source .venv/bin/activate && uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

dev-frontend:
	cd apps/frontend && pnpm dev

dev-tauri:
	cd apps/frontend && pnpm tauri dev

# ─── Testing ────────────────────────────────
test:
	cd apps/backend && source .venv/bin/activate && pytest -v --cov
	cd apps/frontend && pnpm test

test-unit:
	cd apps/backend && source .venv/bin/activate && pytest tests/unit -v

test-integration:
	cd apps/backend && source .venv/bin/activate && pytest tests/integration -v

# ─── Linting ────────────────────────────────
lint:
	cd apps/backend && source .venv/bin/activate && ruff check . && ruff format --check .
	cd apps/frontend && pnpm lint

lint-fix:
	cd apps/backend && source .venv/bin/activate && ruff check --fix . && ruff format .
	cd apps/frontend && pnpm lint --fix

# ─── Database ───────────────────────────────
db-migrate:
	cd apps/backend && source .venv/bin/activate && alembic revision --autogenerate -m "$(msg)"

db-upgrade:
	cd apps/backend && source .venv/bin/activate && alembic upgrade head

db-reset:
	rm -f data/deck-me.db
	$(MAKE) db-upgrade

# ─── Docker ─────────────────────────────────
docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-build:
	docker compose build --no-cache

# ─── Clean ──────────────────────────────────
clean:
	rm -rf data/media/* data/exports/*

clean-all:
	rm -rf data/*
	$(MAKE) db-upgrade
```

---

## 5) macOS App Distribution

### Tauri Build
```bash
cd apps/frontend
pnpm tauri build
# Output: apps/frontend/src-tauri/target/release/bundle/
#   ├── dmg/Deck-Me_0.1.0_aarch64.dmg   (arm64)
#   ├── dmg/Deck-Me_0.1.0_x64.dmg       (Intel)
#   └── macos/Deck-Me.app               (app bundle)
```

### Code Signing (Future)
- Apple Developer account required for distribution outside GitHub
- Sign with `codesign --deep --force --sign "Developer ID" Deck-Me.app`
- Notarize for Gatekeeper: `xcrun notarytool submit`

### Universal Binary (Future)
```bash
# Build for both architectures
pnpm tauri build --target aarch64-apple-darwin
pnpm tauri build --target x86_64-apple-darwin
# Combine into universal binary with lipo
```

---

## 6) Versioning

| Component           | Version Source         | Updated By        |
|---------------------|------------------------|-------------------|
| Backend             | `app/main.py` version  | Manual            |
| Frontend            | `package.json` version | Manual            |
| Tauri app           | `tauri.conf.json`      | Manual            |
| Git tag             | `v0.1.0` format        | `git tag`         |
| Release             | GitHub Releases        | CI on tag push    |

### Bump version:
```bash
# 1. Update version in all files
# 2. Commit
# 3. Tag
git tag v0.1.0
git push origin v0.1.0
# → triggers release CI
```
