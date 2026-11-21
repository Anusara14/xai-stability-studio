"""Experiment Runner, Stability Dashboard and Report Export endpoints.

Database and file work runs in the thread pool, never on the event loop, so slow SQLite writes
from worker processes cannot freeze open SSE streams."""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import time
from collections.abc import AsyncIterator, Callable
from pathlib import Path as FsPath
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, StreamingResponse

from .. import db
from ..schemas import EXPERIMENT_ID, Estimate, ExperimentIn, ExperimentOut
from ..services import export
from ..services.datasets import load
from ..services.estimate import estimate

router = APIRouter(prefix="/api", tags=["experiments"])
ExpId = Annotated[str, Path(pattern=EXPERIMENT_ID)]
POLL_S = 0.5
HEARTBEAT_S = 15.0
_create_lock = asyncio.Lock()  # ponytail: per process; the queue cap is per API instance
_streams = 0


def _row(request: Request, exp_id: str) -> dict[str, Any]:
    row = db.get_experiment(request.app.state.settings.db_url, exp_id)
    if row is None:
        raise HTTPException(404, "Experiment not found.")
    return row


def _done_dir(request: Request, exp_id: str) -> FsPath:
    row = _row(request, exp_id)
    if row["status"] != "done":
        raise HTTPException(409, f"Results are not ready (status: {row['status']}).")
    return request.app.state.settings.runs / exp_id


def _estimate(request: Request, body: ExperimentIn) -> Estimate:
    s = request.app.state.settings
    ds, _ = load(s, body.dataset_id, body.target)  # also validates the dataset and target
    return estimate(body, len(ds.X), len(ds.features), s.study_dir)


@router.post("/experiments/estimate", summary="Estimate a run's duration without starting it")
async def estimate_run(request: Request, body: ExperimentIn) -> Estimate:
    return await run_in_threadpool(_estimate, request, body)


def _enqueue(request: Request, body: ExperimentIn, est: Estimate) -> str:
    s = request.app.state.settings
    if db.count_active(s.db_url) >= s.max_queued:
        raise HTTPException(429, "Too many runs are in progress. Wait for one to finish or cancel one.")
    exp_id = f"e_{secrets.token_hex(16)}"
    db.add_experiment(s.db_url, exp_id, body.model_dump(), est.jobs, est.seconds)
    request.app.state.runner.submit(exp_id)
    return exp_id


@router.post("/experiments", status_code=202, summary="Create and queue a custom experiment")
async def create(request: Request, body: ExperimentIn) -> dict[str, Any]:
    est = await run_in_threadpool(_estimate, request, body)
    async with _create_lock:  # count-then-insert must not interleave between requests
        exp_id = await run_in_threadpool(_enqueue, request, body, est)
    return {"id": exp_id, "status": "queued", "estimate": est.model_dump()}


@router.get("/experiments", summary="Job history (most recent first)")
async def history(request: Request) -> list[ExperimentOut]:
    s = request.app.state.settings
    if not s.expose_history:
        raise HTTPException(404, "Job history is disabled on this server.")
    rows = await run_in_threadpool(db.list_experiments, s.db_url)
    return [ExperimentOut(**r) for r in rows]


@router.get("/experiments/{exp_id}", summary="Status of one experiment")
async def status(request: Request, exp_id: ExpId) -> ExperimentOut:
    return ExperimentOut(**await run_in_threadpool(_row, request, exp_id))


@router.get("/experiments/{exp_id}/events", summary="Live progress as Server-Sent Events")
async def events(request: Request, exp_id: ExpId) -> StreamingResponse:
    global _streams
    s = request.app.state.settings
    await run_in_threadpool(_row, request, exp_id)
    if _streams >= s.max_streams:
        raise HTTPException(429, "Too many live progress connections. Refresh the page later.")
    _streams += 1

    async def stream() -> AsyncIterator[str]:
        global _streams
        last: tuple[str, int] | None = None
        idle, start = 0.0, time.monotonic()
        try:
            while time.monotonic() - start < s.max_stream_s:
                if await request.is_disconnected():
                    return
                row = await asyncio.to_thread(db.get_experiment, s.db_url, exp_id)
                if row is None:
                    return
                state = (row["status"], row["done"])
                if state != last:
                    last, idle = state, 0.0
                    data = {k: row[k] for k in ("status", "done", "total", "error", "estimate_s")}
                    yield f"event: progress\ndata: {json.dumps(data)}\n\n"
                    if row["status"] in db.TERMINAL:
                        return
                elif idle >= HEARTBEAT_S:
                    idle = 0.0
                    yield ": keep-alive\n\n"
                await asyncio.sleep(POLL_S)
                idle += POLL_S
        finally:
            _streams -= 1

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@router.delete("/experiments/{exp_id}", summary="Cancel a queued or running experiment")
async def cancel(request: Request, exp_id: ExpId) -> dict[str, str]:
    row = await run_in_threadpool(_row, request, exp_id)
    if row["status"] in db.TERMINAL:
        return {"id": exp_id, "status": row["status"]}
    return {"id": exp_id, "status": await run_in_threadpool(request.app.state.runner.cancel, exp_id)}


def _read_json(path: FsPath) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _results(request: Request, exp_id: str) -> dict[str, Any]:
    d = _done_dir(request, exp_id)
    return {
        "summary": _read_json(d / "summary.json"),
        "findings": _read_json(d / "ui" / "findings.json"),
        "explanations": _read_json(d / "ui" / "explanations.json"),
        "instances": _read_json(d / "ui" / "instances.json"),
    }


@router.get("/experiments/{exp_id}/results", summary="Summary, chart data and explanations of a finished run")
async def results(request: Request, exp_id: ExpId) -> dict[str, Any]:
    return await run_in_threadpool(_results, request, exp_id)


def _cached(request: Request, exp_id: str, name: str, build: Callable[[FsPath], bytes]) -> FsPath:
    """Build an export once; write to a temp file and rename, so no reader sees a partial file."""
    d = _done_dir(request, exp_id)
    path = d / name
    if not path.exists():
        tmp = d / f".{name}.{secrets.token_hex(4)}.tmp"
        tmp.write_bytes(build(d))
        os.replace(tmp, path)
    return path


@router.get("/experiments/{exp_id}/report.pdf", summary="PDF summary of a finished run")
async def report_pdf(request: Request, exp_id: ExpId) -> FileResponse:
    path = await run_in_threadpool(
        _cached, request, exp_id, "report.pdf", lambda d: export.build_pdf(d, "XAI Stability Studio — run report")
    )
    return FileResponse(path, media_type="application/pdf", filename=f"xss-{exp_id[2:10]}-report.pdf")


@router.get("/experiments/{exp_id}/export.zip", summary="Tables (CSV), figures (PNG) and JSON of a run")
async def export_zip(request: Request, exp_id: ExpId) -> FileResponse:
    path = await run_in_threadpool(_cached, request, exp_id, "export.zip", export.build_zip)
    return FileResponse(path, media_type="application/zip", filename=f"xss-{exp_id[2:10]}-export.zip")
