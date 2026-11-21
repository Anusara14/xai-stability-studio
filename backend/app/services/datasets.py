"""Benchmarks and user uploads (proposal §17.2 Dataset Manager; master prompt §5 upload safety).

Uploads are parsed as CSV text only — never unpickled or executed — and stored under a random id."""

from __future__ import annotations

import csv
import io
import re
import secrets
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import HTTPException
from xaistab.data import BENCHMARKS, Dataset, from_frame, load_benchmark

from .. import db
from ..schemas import TargetSpec
from ..settings import Settings

PUBLIC_BENCHMARKS = ("breast_cancer", "heart_disease", "wine_quality")  # iris is for debugging only
MAX_CATEGORIES = 30
MIN_CLASS = 10
BENCHMARK_NOTES = {
    "breast_cancer": "Many correlated features, which stress explanation stability.",
    "heart_disease": "Mixed numeric and categorical features; small sample.",
    "wine_quality": "Larger sample; imbalanced (few 'good' wines).",
}


def bad(msg: str, code: int = 400) -> HTTPException:
    return HTTPException(status_code=code, detail=msg)


def list_benchmarks(s: Settings) -> list[dict[str, Any]]:
    out = []
    for name in PUBLIC_BENCHMARKS:
        spec = BENCHMARKS[name]
        ds = load_benchmark(name, s.raw_dir)
        out.append(
            {
                "id": name,
                "title": spec.title,
                "rows": len(ds.X),
                "features": len(ds.features),
                "categorical": list(ds.categorical),
                "target_rule": spec.rule_text,
                "positive_rate": round(ds.positive_rate, 4),
                "doi": spec.citation_doi,
                "licence": "CC BY 4.0",
                "note": BENCHMARK_NOTES[name],
            }
        )
    return out


# ---------------------------------------------------------------- upload
MAX_LISTED_VALUES = 20  # the target picker lists the values of low-cardinality columns


def _values(col: pd.Series) -> list[str] | None:
    vals = col.dropna().unique()
    if len(vals) > MAX_LISTED_VALUES:
        return None
    return sorted(str(v) for v in vals)


def _column_info(df: pd.DataFrame) -> list[dict[str, Any]]:
    return [
        {
            "name": c,
            "kind": "numeric" if pd.api.types.is_numeric_dtype(df[c]) else "categorical",
            "missing_pct": round(float(df[c].isna().mean() * 100), 2),
            "unique": int(df[c].nunique(dropna=True)),
            "values": _values(df[c]),
        }
        for c in df.columns
    ]


def parse_csv(raw: bytes, s: Settings) -> pd.DataFrame:
    """Validate and parse an uploaded CSV. Raises HTTP 400/413 with a plain-language reason."""
    if len(raw) > s.max_upload_bytes:
        raise bad(f"The file is larger than {s.max_upload_bytes // (1024 * 1024)} MB.", 413)
    if not raw.strip():
        raise bad("The file is empty.")
    if b"\x00" in raw:
        raise bad("This does not look like a text CSV file (it contains binary data).")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise bad("The file is not UTF-8 text. Save it as 'CSV UTF-8' and try again.") from None
    try:
        header = [h.strip() for h in next(csv.reader(io.StringIO(text)), [])]
    except csv.Error:
        raise bad("The first row could not be read as CSV column names.") from None
    if len(header) > s.max_features + 1:  # checked before pandas builds a frame of that width
        raise bad(f"The file has more than {s.max_features + 1} columns (features plus one target).")
    if len(set(header)) != len(header):  # pandas would silently rename duplicates to "a.1"
        raise bad("Column names must be unique.")
    try:
        df = pd.read_csv(io.StringIO(text), nrows=s.max_rows + 1, skipinitialspace=True)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, ValueError) as e:
        raise bad(f"The file could not be read as CSV: {str(e).splitlines()[0][:200]}") from None
    cols = [str(c).strip() for c in df.columns]
    if any(not c or c.lower().startswith("unnamed:") for c in cols):
        raise bad("Every column needs a header name in the first row.")
    if len(set(cols)) != len(cols):
        raise bad("Column names must be unique.")
    if any(len(c) > 200 for c in cols):
        raise bad("Column names must be at most 200 characters.")
    df.columns = cols
    if len(df) > s.max_rows:
        raise bad(f"The file has more than {s.max_rows:,} rows.")
    if len(df) < s.min_rows:
        raise bad(f"The file needs at least {s.min_rows} rows.")
    if not 2 <= df.shape[1] <= s.max_features + 1:
        raise bad(f"The file needs between 2 and {s.max_features + 1} columns (features plus one target).")
    num = df.select_dtypes("number")
    if not np.isfinite(num.to_numpy(dtype=float)[~num.isna().to_numpy()]).all():
        raise bad("The file contains infinite values (inf). Replace them with numbers or leave the cells empty.")
    return df


def save_upload(s: Settings, raw: bytes, filename: str) -> dict[str, Any]:
    if not filename.lower().endswith(".csv"):
        raise bad("Only .csv files are accepted.")
    df = parse_csv(raw, s)
    ds_id = f"u_{secrets.token_hex(16)}"
    s.uploads.mkdir(parents=True, exist_ok=True)
    df.to_csv(upload_path(s, ds_id), index=False)
    display = re.sub(r"[^\w .()-]", "_", Path(filename).name)[:120] or "upload.csv"
    info = _column_info(df)
    db.add_dataset(s.db_url, {"id": ds_id, "name": display, "path": f"{ds_id}.csv", "rows": len(df), "columns": info})
    return {"id": ds_id, "name": display, "rows": len(df), "columns": info}


# ---------------------------------------------------------------- loading
def upload_path(s: Settings, ds_id: str) -> Path:
    """Derived from the id, never stored as an absolute path (the data dir may move)."""
    return s.uploads / f"{ds_id}.csv"


def _upload_frame(s: Settings, ds_id: str) -> tuple[dict[str, Any], pd.DataFrame]:
    row = db.get_dataset(s.db_url, ds_id)
    if row is None:
        raise bad("Dataset not found.", 404)
    path = upload_path(s, ds_id)
    if not path.exists():
        raise bad("Dataset file no longer exists (uploads are deleted after the retention period).", 404)
    return row, pd.read_csv(path)


def load(s: Settings, ds_id: str, target: TargetSpec | None) -> tuple[Dataset, dict[str, Any]]:
    """Return a clean engine Dataset plus notes (rows dropped, etc.)."""
    if ds_id in PUBLIC_BENCHMARKS:
        return load_benchmark(ds_id, s.raw_dir), {"dropped_rows": 0}
    if target is None:
        raise bad("Choose a target column for an uploaded dataset.")
    _, df = _upload_frame(s, ds_id)
    if target.column not in df.columns:
        raise bad(f"Target column '{target.column}' is not in the file.")
    feats = [c for c in df.columns if c != target.column]
    for c in feats:
        if not pd.api.types.is_numeric_dtype(df[c]) and df[c].nunique() > MAX_CATEGORIES:
            raise bad(f"Column '{c}' has more than {MAX_CATEGORIES} text categories. Remove or encode it first.")
    n_file = len(df)
    df = df.dropna(subset=feats).reset_index(drop=True)  # complete cases, as for the benchmarks (proposal §13)
    try:
        ds = from_frame(df, target.column, name="custom", positive=target.positive, threshold=target.threshold)
    except ValueError as e:
        raise bad(str(e)) from None
    counts = np.bincount(ds.y, minlength=2)
    if counts.min() < MIN_CLASS:
        raise bad(f"Each target class needs at least {MIN_CLASS} rows after removing incomplete rows.")
    if len(ds.X) < s.min_rows:
        raise bad(f"Only {len(ds.X)} complete rows remain; at least {s.min_rows} are needed.")
    # incomplete rows, duplicates and rows without a target are all removed (proposal §13)
    return ds, {"dropped_rows": n_file - len(ds.X)}


def profile(s: Settings, ds_id: str, target: TargetSpec | None) -> dict[str, Any]:
    if ds_id in PUBLIC_BENCHMARKS:
        ds = load_benchmark(ds_id, s.raw_dir)
        frame = ds.X
        name, cols = BENCHMARKS[ds_id].title, _column_info(ds.X)
        y: np.ndarray | None = ds.y
    else:
        row, frame = _upload_frame(s, ds_id)
        name, cols = row["name"], row["columns"]
        y = load(s, ds_id, target)[0].y if target else None  # complete cases only
    out: dict[str, Any] = {
        "id": ds_id,
        "name": name,
        "rows": int(len(frame)),
        "features": int(frame.shape[1] - (0 if ds_id in PUBLIC_BENCHMARKS else 1)),
        "missing_pct": round(float(frame.isna().to_numpy().mean() * 100), 2),
        "columns": cols,
    }
    if y is not None:
        n1 = int(y.sum())
        out["class_balance"] = {"negative": int(len(y) - n1), "positive": n1}
        out["usable_rows"] = int(len(y))  # after removing incomplete and duplicate rows
    return out
