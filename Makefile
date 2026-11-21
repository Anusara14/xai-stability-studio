# Requires uv (https://docs.astral.sh/uv/). Windows: run from Git Bash or WSL.
.PHONY: install test lint typecheck study tiny analyze

install:
	uv sync

test:
	uv run pytest engine --cov=xaistab --cov-report=term-missing --cov-fail-under=90

lint:
	uv run ruff check engine && uv run ruff format --check engine

typecheck:
	uv run mypy engine/xaistab

tiny:
	uv run xaistab all --config study/tiny.yaml

study:
	uv run xaistab all --config study/config.yaml

analyze:
	uv run xaistab analyze --config study/config.yaml
