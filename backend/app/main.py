"""XAI Stability Studio API. Run: `uv run uvicorn app.main:app --app-dir backend --port 8000`."""

from __future__ import annotations

import logging
import shutil
import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import db
from .jobs import JobRunner
from .routers import datasets, experiments, study
from .settings import Settings

log = logging.getLogger("xss")
DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
API_CSP = "default-src 'none'; frame-ancestors 'none'"
MULTIPART_SLACK = 64 * 1024  # multipart headers around the file


def sweep(s: Settings) -> int:
    """Delete uploads and run folders older than the retention period (bounded disk use)."""
    cutoff = time.time() - s.retention_days * 86400
    n = 0
    for folder in (s.uploads, s.runs):
        for p in folder.glob("*") if folder.exists() else []:
            if p.stat().st_mtime < cutoff:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
                n += 1
    return n


class RateLimiter:
    """Sliding one-minute window per client IP for state-changing requests.
    ponytail: in-memory and per process; use a shared store (e.g. Redis) behind several replicas."""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        if len(self.hits) > 10_000:  # forget idle clients so the table cannot grow without bound
            self.hits = defaultdict(deque, {k: q for k, q in self.hits.items() if q and now - q[-1] <= 60})
        q = self.hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute:
            return False
        q.append(now)
        return True


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        s.data_dir.mkdir(parents=True, exist_ok=True)
        n = db.fail_interrupted(s.db_url)
        if n:
            log.warning("marked %d interrupted run(s) as failed", n)
        removed = sweep(s)
        if removed:
            log.info("retention: removed %d upload(s)/run folder(s)", removed)
        for p in (s.raw_dir, s.study_dir):
            if not p.exists():
                log.warning("%s does not exist; set XSS_RAW_DIR / XSS_STUDY_DIR", p)
        app.state.runner = JobRunner(s)
        yield
        app.state.runner.shutdown()
        db.dispose(s.db_url)

    app = FastAPI(
        title="XAI Stability Studio API",
        version="1.0.0",
        description="Run and inspect explanation-stability experiments (built-in vs SHAP/LIME under data degradation).",
        lifespan=lifespan,
    )
    app.state.settings = s
    limiter = RateLimiter(s.rate_limit_per_min)

    @app.middleware("http")
    async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            size = request.headers.get("content-length", "")
            if size.isdigit() and int(size) > s.max_upload_bytes + MULTIPART_SLACK:  # before the body is read
                return JSONResponse({"detail": "The request is too large (limit 5 MB)."}, 413)
            # ponytail: X-Forwarded-For is not trusted; behind a proxy all clients share one bucket.
            ip = request.client.host if request.client else "unknown"
            if not limiter.allow(ip):
                return JSONResponse(
                    {"detail": "Too many requests. Wait a minute and try again."}, 429, {"Retry-After": "60"}
                )
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        if not request.url.path.startswith(DOCS_PATHS):
            response.headers["Content-Security-Policy"] = API_CSP
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(s.cors_origins),
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
        max_age=600,
    )

    @app.get("/api/health", tags=["health"], summary="Liveness and study availability")
    async def health() -> dict[str, object]:
        return {"status": "ok", "study_available": (s.study_dir / "summary.json").exists()}

    for r in (datasets.router, experiments.router, study.router):
        app.include_router(r)
    return app


app = create_app()
