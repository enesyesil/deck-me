.PHONY: help dev backend frontend lint test clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Development ────────────────────────────

dev: ## Start both backend and frontend (parallel)
	@echo "Starting backend..."
	cd apps/backend && source .venv/bin/activate && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 &
	@echo "Starting frontend..."
	cd apps/frontend && pnpm dev &
	@wait

backend: ## Start backend only
	cd apps/backend && source .venv/bin/activate && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

frontend: ## Start frontend only
	cd apps/frontend && pnpm dev

# ─── Quality ────────────────────────────────

lint: ## Run linters
	cd apps/backend && source .venv/bin/activate && ruff check app/ && ruff format --check app/
	cd apps/frontend && pnpm lint

format: ## Auto-format code
	cd apps/backend && source .venv/bin/activate && ruff format app/

test: ## Run all tests
	cd apps/backend && source .venv/bin/activate && pytest tests/ -v --cov=app

# ─── Setup ──────────────────────────────────

install: ## Install all dependencies
	cd apps/backend && python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
	cd apps/frontend && pnpm install

playwright-install: ## Install Playwright browsers for PDF export
	cd apps/backend && source .venv/bin/activate && playwright install chromium

# ─── Cleanup ────────────────────────────────

clean: ## Remove generated files
	rm -rf apps/backend/data apps/backend/.pytest_cache apps/backend/htmlcov
	rm -rf apps/frontend/.next apps/frontend/out
