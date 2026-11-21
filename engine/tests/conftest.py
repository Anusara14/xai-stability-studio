from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from xaistab.config import Scenario, StudyConfig
from xaistab.data import Dataset, load_benchmark

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"


@pytest.fixture(scope="session")
def raw_dir() -> Path:
    return RAW


@pytest.fixture(scope="session")
def heart() -> Dataset:
    return load_benchmark("heart_disease", RAW)


@pytest.fixture(scope="session")
def iris() -> Dataset:
    return load_benchmark("iris", RAW)


@pytest.fixture
def mixed() -> Dataset:
    """Small synthetic table with numeric, binary and categorical columns, including the
    name-prefix trap ('cp' and 'cp_x')."""
    rng = np.random.default_rng(0)
    n = 200
    X = pd.DataFrame(
        {
            "cp": rng.choice([1.0, 2.0, 3.0], n),
            "cp_x": rng.normal(size=n),
            "age": rng.normal(50, 10, n),
            "sex": rng.choice([0.0, 1.0], n),
        }
    )
    y = ((X.cp_x + 0.5 * (X.cp == 2) + rng.normal(0, 0.5, n)) > 0).astype(int).to_numpy()
    return Dataset("mixed", X, y, categorical=("cp",), binary=("sex",))


def small_cfg(tmp_path: Path, **kw: object) -> StudyConfig:
    base = dict(
        datasets=("iris",),
        repeats=2,
        n_local=6,
        lime_samples=60,
        lime_floor_runs=1,
        perm_repeats=2,
        tune=False,
        n_jobs=1,
        raw_dir=str(RAW),
        cache_dir=str(tmp_path / "cache"),
        results_dir=str(tmp_path / "results"),
        scenarios=(
            Scenario("S0_baseline"),
            Scenario("S3_miss20", missing=0.2, family="missing", level=20),
            Scenario("S7_noise20", noise=0.2, family="noise", level=20),
        ),
    )
    base.update(kw)
    return StudyConfig(**base)  # type: ignore[arg-type]
