# API + experiment engine. Build from the repo root: docker build -f backend/Dockerfile .
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.10.10 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv PATH="/opt/venv/bin:$PATH"
# dependencies first so code changes do not reinstall them
COPY pyproject.toml uv.lock ./
COPY engine/pyproject.toml engine/
COPY backend/pyproject.toml backend/
RUN mkdir -p engine/xaistab backend/app && uv sync --frozen --no-dev --no-install-workspace
COPY engine engine
COPY backend backend
COPY study/results study/results
COPY data/raw data/raw
RUN uv sync --frozen --no-dev && useradd --create-home studio && mkdir -p /data && chown studio /data
USER studio
ENV XSS_DATA_DIR=/data XSS_STUDY_DIR=/app/study/results XSS_RAW_DIR=/app/data/raw
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
