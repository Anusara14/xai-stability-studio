# Requires uv (https://docs.astral.sh/uv/). Windows: run from Git Bash or WSL.
.PHONY: install test test-engine test-backend test-frontend e2e lighthouse lint typecheck study tiny analyze api

install:
	uv sync
	cd frontend && npm ci

test: test-engine test-backend test-frontend

test-engine:
	uv run pytest engine --cov=xaistab --cov-report=term-missing --cov-fail-under=90

test-backend:
	uv run pytest backend --cov=app --cov-report=term-missing --cov-fail-under=90

test-frontend:
	cd frontend && npm test

# builds the frontend and starts both servers itself (ports 3100/8100, throwaway data folder)
e2e:
	cd frontend && npx playwright test

# needs `make api` and `cd frontend && npm run build && npm start` running; fails under 90
lighthouse:
	cd frontend && node scripts/lighthouse.mjs

lint:
	uv run ruff check engine backend study && uv run ruff format --check engine backend study
	cd frontend && npx eslint && npx prettier --check .

typecheck:
	uv run mypy engine/xaistab backend/app
	cd frontend && npx tsc --noEmit

tiny:
	uv run xaistab all --config study/tiny.yaml

study:
	uv run xaistab all --config study/config.yaml

analyze:
	uv run xaistab analyze --config study/config.yaml

api:
	uv run uvicorn app.main:app --app-dir backend --reload --port 8000
