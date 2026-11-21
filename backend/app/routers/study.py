"""Precomputed benchmark study (master prompt §5: GET /api/study/results)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/api", tags=["study"])


@lru_cache(maxsize=4)
def _load(path: Path, mtime_ns: int) -> Any:  # mtime in the key: a re-analysed study is picked up
    return json.loads(path.read_text(encoding="utf-8"))


def read(path: Path) -> Any:
    if not path.exists():
        raise HTTPException(404, "The benchmark study has not been run yet (make study).")
    return _load(path, path.stat().st_mtime_ns)


@router.get("/study/results", summary="Summary (RQ answers, H1–H3 verdicts, tests) and chart data of the full study")
async def study_results(request: Request, explanations: bool = False) -> dict[str, Any]:
    d: Path = request.app.state.settings.study_dir
    out = {"summary": read(d / "summary.json"), "findings": read(d / "ui" / "findings.json")}
    if explanations:
        out["explanations"] = read(d / "ui" / "explanations.json")
    return out
