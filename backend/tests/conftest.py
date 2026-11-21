from __future__ import annotations

import io
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from app.main import create_app
from app.settings import REPO, Settings
from fastapi.testclient import TestClient


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return replace(
        Settings(),
        data_dir=tmp_path / "data",
        database_url="",
        study_dir=REPO / "study" / "results",
        raw_dir=REPO / "data" / "raw",
        workers=1,
        max_queued=4,
        rate_limit_per_min=1000,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as c:
        yield c


def csv_bytes(n: int = 200, seed: int = 0) -> bytes:
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(
        {
            "age": rng.normal(50, 10, n).round(1),
            "dose": rng.normal(size=n).round(3),
            "group": rng.choice(["a", "b", "c"], n),
            "score": rng.normal(size=n).round(3),
        }
    )
    df["outcome"] = np.where(df.dose + 0.5 * (df.group == "b") + rng.normal(0, 0.7, n) > 0.2, "yes", "no")
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode()


def upload(client: TestClient, data: bytes | None = None, name: str = "patients.csv") -> dict:
    r = client.post("/api/datasets/upload", files={"file": (name, data or csv_bytes(), "text/csv")})
    assert r.status_code == 201, r.text
    return r.json()
