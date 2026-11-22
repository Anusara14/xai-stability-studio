"""Benchmark datasets and user tables (proposal §12, §13 'Cleaning' and 'Target encoding')."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Dataset:
    """A clean binary-classification table. `y` is 0/1; `X` keeps original column names."""

    name: str
    X: pd.DataFrame
    y: np.ndarray
    categorical: tuple[str, ...] = ()  # one-hot encoded
    binary: tuple[str, ...] = ()  # 0/1 columns: kept numeric, never noised

    def __post_init__(self) -> None:
        if len(self.X) != len(self.y):
            raise ValueError("X and y lengths differ")
        if set(np.unique(self.y)) != {0, 1}:
            raise ValueError("target must contain both classes 0 and 1")
        missing = (set(self.categorical) | set(self.binary)) - set(self.X.columns)
        if missing:
            raise ValueError(f"columns not in X: {sorted(missing)}")

    @property
    def features(self) -> list[str]:
        return list(self.X.columns)

    @property
    def numeric(self) -> list[str]:
        return [c for c in self.X.columns if c not in self.categorical]

    @property
    def noise_cols(self) -> list[str]:
        """Continuous columns that receive Gaussian noise (categoricals and binaries excluded)."""
        return [c for c in self.numeric if c not in self.binary]

    @property
    def positive_rate(self) -> float:
        return float(self.y.mean())


@dataclass(frozen=True)
class BenchmarkSpec:
    uci_id: int
    title: str
    target: str
    rule: Callable[[pd.Series], pd.Series]
    rule_text: str
    drop: tuple[str, ...] = ()
    categorical: tuple[str, ...] = ()
    binary: tuple[str, ...] = ()
    row_filter: Callable[[pd.DataFrame], pd.Series] | None = None
    citation_doi: str = ""


BENCHMARKS: dict[str, BenchmarkSpec] = {
    "breast_cancer": BenchmarkSpec(
        17,
        "Breast Cancer Wisconsin (Diagnostic)",
        "Diagnosis",
        lambda s: s == "M",
        'Diagnosis == "M"',
        drop=("ID",),
        citation_doi="10.24432/C5DW2B",
    ),
    "heart_disease": BenchmarkSpec(
        45,
        "Heart Disease (Cleveland)",
        "num",
        lambda s: s > 0,
        "num > 0",
        categorical=("cp", "restecg", "slope", "thal"),
        binary=("sex", "fbs", "exang"),
        citation_doi="10.24432/C52P4X",
    ),
    "wine_quality": BenchmarkSpec(
        186,
        "Wine Quality (red)",
        "quality",
        lambda s: s >= 7,
        "quality >= 7",
        drop=("color",),
        row_filter=lambda d: d["color"] == "red",
        citation_doi="10.24432/C56S3T",
    ),
    # debugging only, never reported (master prompt §2.1)
    "iris": BenchmarkSpec(
        53,
        "Iris (debug only)",
        "class",
        lambda s: s == "Iris-versicolor",
        'class == "Iris-versicolor"',
    ),
    # extension study only (larger, higher-dimensional). Appended last so the seed index of every
    # earlier dataset, and therefore the main study's results, stays the same.
    "spambase": BenchmarkSpec(
        94,
        "Spambase",
        "Class",
        lambda s: s == 1,
        "Class = 1 (spam)",
        citation_doi="10.24432/C53G6X",
    ),
}


def _fetch_raw(name: str, raw_dir: Path) -> pd.DataFrame:
    path = raw_dir / f"{name}.csv"
    if path.exists():
        return pd.read_csv(path)
    from ucimlrepo import fetch_ucirepo  # network; only on first use

    spec = BENCHMARKS[name]
    raw = fetch_ucirepo(id=spec.uci_id).data.original
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw.to_csv(path, index=False)
    with (raw_dir / "SOURCES.md").open("a", encoding="utf-8") as fh:
        fh.write(
            f"- `{name}.csv` — {spec.title}, UCI ML Repository id {spec.uci_id}, "
            f"doi:{spec.citation_doi or 'n/a'}, licence CC BY 4.0, "
            f"downloaded {dt.date.today().isoformat()} via ucimlrepo, {raw.shape[0]} rows.\n"
        )
    return raw


def load_benchmark(name: str, raw_dir: str | Path = "data/raw") -> Dataset:
    """Load, clean and binarise a benchmark exactly as proposal §13 describes."""
    if name not in BENCHMARKS:
        raise KeyError(f"unknown benchmark {name!r}")
    spec = BENCHMARKS[name]
    df = _fetch_raw(name, Path(raw_dir))
    if spec.row_filter is not None:
        df = df[spec.row_filter(df)]
    df = df.drop(columns=[c for c in spec.drop if c in df.columns])
    df = df.dropna().drop_duplicates().reset_index(drop=True)  # complete cases, then dedup
    y = spec.rule(df.pop(spec.target)).astype(int).to_numpy()
    X = df.astype(float)
    return Dataset(name, X, y, spec.categorical, spec.binary)


def split(
    ds: Dataset, repeat: int, test_size: float = 0.30
) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray, np.ndarray]:
    """Stratified train/test split for one repeat. The same repeat gives the same split in
    every scenario, so S0 and Sx differ only by the degradation (proposal §13)."""
    from sklearn.model_selection import train_test_split

    Xtr, Xte, ytr, yte = train_test_split(ds.X, ds.y, test_size=test_size, stratify=ds.y, random_state=repeat)
    return Xtr.reset_index(drop=True), Xte.reset_index(drop=True), ytr, yte


def from_frame(
    df: pd.DataFrame,
    target: str,
    name: str = "custom",
    positive: str | float | None = None,
    threshold: float | None = None,
    categorical: tuple[str, ...] | None = None,
) -> Dataset:
    """Build a Dataset from a user table. Numeric targets need `threshold` (y = target >= t)
    unless already 0/1; other targets need `positive` (y = target == positive)."""
    if target not in df.columns:
        raise ValueError(f"target column {target!r} not found")
    df = df.dropna(subset=[target]).drop_duplicates().reset_index(drop=True)
    t = df.pop(target)
    if threshold is not None:
        if not pd.api.types.is_numeric_dtype(t):
            raise ValueError("a threshold needs a numeric target")
        y = (t >= threshold).astype(int)
    elif positive is not None:
        y = (t.astype(str) == str(positive)).astype(int)
    elif set(pd.unique(t)) <= {0, 1}:
        y = t.astype(int)
    else:
        raise ValueError("choose a positive class or a threshold for the target")
    if categorical is None:
        categorical = tuple(c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c]))
    X = df.copy()
    for c in X.columns:
        if c not in categorical:
            X[c] = pd.to_numeric(X[c], errors="raise").astype(float)
        else:
            X[c] = X[c].astype(str).where(X[c].notna())
    binary = tuple(c for c in X.columns if c not in categorical and set(pd.unique(X[c].dropna())) <= {0.0, 1.0})
    return Dataset(name, X, y.to_numpy(), tuple(categorical), binary)
