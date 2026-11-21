# Requires uv (https://docs.astral.sh/uv/). Windows: run from Git Bash or WSL.
.PHONY: install test test-engine test-backend lint typecheck study tiny analyze api

install:
	uv sync

test: test-engine test-backend

test-engine:
	uv run pytest engine --cov=xaistab --cov-report=term-missing --cov-fail-under=90

test-backend:
	uv run pytest backend --cov=app --cov-report=term-missing --cov-fail-under=90

lint:
	uv run ruff check engine backend study && uv run ruff format --check engine backend study

typecheck:
	uv run mypy engine/xaistab backend/app

tiny:
	uv run xaistab all --config study/tiny.yaml

study:
	uv run xaistab all --config study/config.yaml

analyze:
	uv run xaistab analyze --config study/config.yaml

api:
	uv run uvicorn app.main:app --app-dir backend --reload --port 8000
