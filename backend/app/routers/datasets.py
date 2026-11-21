"""Dataset Manager and Degradation Lab endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, File, HTTPException, Path, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from ..schemas import DATASET_ID, DegradeIn, TargetSpec
from ..services import datasets as svc
from ..services.preview import preview

router = APIRouter(prefix="/api", tags=["datasets"])
DatasetId = Annotated[str, Path(pattern=DATASET_ID)]


@router.get("/datasets", summary="List the benchmark datasets")
async def list_datasets(request: Request) -> list[dict[str, Any]]:
    return await run_in_threadpool(svc.list_benchmarks, request.app.state.settings)


@router.post("/datasets/upload", status_code=201, summary="Upload a CSV (≤ 5 MB, ≤ 50,000 rows, ≤ 100 features)")
async def upload(
    request: Request, file: Annotated[UploadFile, File(description="UTF-8 CSV with a header row")]
) -> dict[str, Any]:
    s = request.app.state.settings
    raw = await file.read(s.max_upload_bytes + 1)  # never read more than the limit + 1 byte
    return await run_in_threadpool(svc.save_upload, s, raw, file.filename or "")


@router.get("/datasets/{dataset_id}/profile", summary="Rows, features, missing values and class balance")
async def profile(
    request: Request,
    dataset_id: DatasetId,
    target: Annotated[str | None, Query(max_length=200)] = None,
    positive: Annotated[str | None, Query(max_length=200)] = None,
    threshold: float | None = None,
) -> dict[str, Any]:
    spec = None
    if target:
        try:
            spec = TargetSpec(column=target, positive=positive, threshold=threshold)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
    return await run_in_threadpool(svc.profile, request.app.state.settings, dataset_id, spec)


@router.post("/degrade/preview", summary="Before/after preview of degraded training rows")
async def degrade_preview(request: Request, body: DegradeIn) -> dict[str, Any]:
    return await run_in_threadpool(preview, request.app.state.settings, body)
