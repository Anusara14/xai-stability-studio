"""Degradation Lab preview: the same engine functions the experiments use (one source of truth)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from xaistab.config import Scenario
from xaistab.data import split
from xaistab.degrade import choose_mar_driver, degrade, missing_rate

from ..schemas import DegradeIn
from ..settings import Settings
from .datasets import load

PREVIEW_SEED = 2026


def _cells(df: pd.DataFrame) -> list[list[float | str | None]]:
    out: list[list[float | str | None]] = []
    for row in df.itertuples(index=False):
        out.append(
            [
                None if pd.isna(v) else (round(float(v), 4) if isinstance(v, (int, float, np.number)) else str(v))
                for v in row
            ]
        )
    return out


def preview(s: Settings, req: DegradeIn) -> dict[str, Any]:
    ds, _ = load(s, req.dataset_id, req.target)
    Xtr, _, ytr, _ = split(ds, 0)
    sc = Scenario("preview", missing=req.missing, noise=req.noise, mechanism=req.mechanism)
    driver = (
        choose_mar_driver(Xtr, ytr, ds.noise_cols or ds.numeric) if req.mechanism == "MAR" and req.missing else None
    )
    after = degrade(Xtr, sc, ds.noise_cols, np.random.default_rng(PREVIEW_SEED), driver)
    rows = Xtr.head(req.n_rows)
    rows_after = after.head(req.n_rows)
    changed = ~((rows == rows_after) | (rows.isna() & rows_after.isna()))
    return {
        "columns": ds.features,
        "noised_columns": ds.noise_cols,
        "mar_driver": driver,
        "before": _cells(rows),
        "after": _cells(rows_after),
        "changed": changed.to_numpy().tolist(),
        "missing_rate": round(missing_rate(after), 4),
        "train_rows": len(Xtr),
    }
