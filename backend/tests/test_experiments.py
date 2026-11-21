from __future__ import annotations

import io
import json
import time
import zipfile
from dataclasses import replace

import pytest
from app import db
from app.jobs import scenario_from, study_config
from app.main import create_app
from app.schemas import ExperimentIn, ScenarioIn
from app.settings import REPO
from fastapi.testclient import TestClient

from .conftest import upload

TINY = {"models": ["LR", "DT"], "scenarios": [{"missing": 0.2}], "repeats": 1, "n_local": 5, "lime_samples": 100}


def wait(client: TestClient, exp_id: str, timeout: float = 240) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        r = client.get(f"/api/experiments/{exp_id}").json()
        if r["status"] in db.TERMINAL:
            return r
        time.sleep(0.2)
    raise AssertionError("experiment did not finish")


def wait_for(client: TestClient, exp_id: str, ok, timeout: float = 240) -> dict:  # type: ignore[no-untyped-def]
    end = time.time() + timeout
    while time.time() < end:
        r = client.get(f"/api/experiments/{exp_id}").json()
        if ok(r):
            return r
        time.sleep(0.2)
    raise AssertionError(f"condition not reached: {r}")


def test_scenario_naming() -> None:
    assert scenario_from(1, ScenarioIn(missing=0.2)).name == "C1_miss20"
    s = scenario_from(2, ScenarioIn(missing=0.1, noise=0.1))
    assert (s.name, s.family, s.level) == ("C2_miss10_noise10", "combined", 10.0)
    assert scenario_from(3, ScenarioIn(missing=0.2, mechanism="MAR")).family == "mar"
    assert scenario_from(4, ScenarioIn(missing=0.2, imputer="knn")).name == "C4_miss20_KNN"
    assert scenario_from(5, ScenarioIn(noise=0.05)).family == "noise"


def test_study_config_caps(tmp_path) -> None:  # type: ignore[no-untyped-def]
    req = ExperimentIn(dataset_id="heart_disease", **TINY)
    cfg = study_config(req, tmp_path, REPO / "data" / "raw")
    assert cfg.scenarios[0].name == "S0_baseline" and cfg.n_jobs == 1 and cfg.perm_repeats == 5


@pytest.mark.parametrize(
    "bad",
    [
        {"scenarios": [{"missing": 0, "noise": 0}]},
        {"scenarios": [{"missing": 0, "mechanism": "MAR", "noise": 0.1}]},
        {"repeats": 6},
        {"lime_samples": 5000},
        {"n_local": 100},
        {"models": ["LR", "LR"]},
        {"models": ["SVM"]},
        {"scenarios": [{"missing": 0.1}] * 9},
        {"unexpected": 1},
    ],
)
def test_request_validation(client: TestClient, bad: dict) -> None:
    body = {"dataset_id": "heart_disease", **TINY, **bad}
    assert client.post("/api/experiments/estimate", json=body).status_code == 422


def test_estimate(client: TestClient) -> None:
    small = client.post("/api/experiments/estimate", json={"dataset_id": "heart_disease", **TINY}).json()
    assert small["jobs"] == 2 and small["seconds"] > 0 and small["warnings"] == []
    big = {
        "dataset_id": "wine_quality",
        "scenarios": [{"missing": 0.1}] * 8,
        "repeats": 5,
        "n_local": 30,
        "lime_samples": 500,
        "tune": True,
    }
    e = client.post("/api/experiments/estimate", json=big).json()
    assert e["jobs"] == 45 and e["seconds"] > small["seconds"] and e["warnings"]


def test_lifecycle_upload_run_results_exports(client: TestClient, settings) -> None:  # type: ignore[no-untyped-def]
    up = upload(client)
    body = {
        "dataset_id": up["id"],
        "target": {"column": "outcome", "positive": "yes"},
        **TINY,
        "models": ["LR", "DT", "RF"],
        "scenarios": [{"missing": 0.2}, {"noise": 0.1}],
    }
    r = client.post("/api/experiments", json=body)
    assert r.status_code == 202, r.text
    exp_id = r.json()["id"]
    assert r.json()["estimate"]["jobs"] == 3
    # live progress over SSE until the run finishes (with a deadline so CI can never hang)
    seen = []
    deadline = time.time() + 240
    with client.stream("GET", f"/api/experiments/{exp_id}/events") as s:
        for line in s.iter_lines():
            assert time.time() < deadline, "SSE did not reach a terminal state"
            if line.startswith("data:"):
                seen.append(json.loads(line[5:]))
                if seen[-1]["status"] in db.TERMINAL:
                    break
    assert seen[-1]["status"] == "done", seen[-1]
    assert [e["done"] for e in seen] == sorted(e["done"] for e in seen) and seen[-1]["done"] == 3
    res = client.get(f"/api/experiments/{exp_id}/results").json()
    assert res["summary"]["meta"]["configs"] == ["LR-coef", "DT-imp", "RF-SHAP", "RF-LIME"]
    assert set(res["findings"]) >= {"stability_curves", "frontier", "heatmap"}
    assert res["explanations"]["custom"]["features"] == ["age", "dose", "group", "score"]
    assert len(res["instances"]["rows"]) == 5
    pdf = client.get(f"/api/experiments/{exp_id}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:5] == b"%PDF-" and len(pdf.content) > 5000
    assert client.get(f"/api/experiments/{exp_id}/report.pdf").content == pdf.content  # cached
    z = zipfile.ZipFile(io.BytesIO(client.get(f"/api/experiments/{exp_id}/export.zip").content))
    names = set(z.namelist())
    assert {"summary.json", "request.json", "tables/T1_overall_stability.csv", "ui/findings.json"} <= names
    assert not any(n.startswith("cache/") or n.endswith(".csv") and "uploads" in n for n in names)
    hist = client.get("/api/experiments").json()
    assert hist[0]["id"] == exp_id and hist[0]["status"] == "done"
    assert client.delete(f"/api/experiments/{exp_id}").json()["status"] == "done"  # already finished


def test_cancel_running_job(client: TestClient) -> None:
    body = {
        "dataset_id": "breast_cancer",
        "scenarios": [{"missing": 0.1}, {"noise": 0.1}],
        "repeats": 5,
        "n_local": 30,
        "lime_samples": 500,
    }
    exp_id = client.post("/api/experiments", json=body).json()["id"]
    queued = client.post("/api/experiments", json={**body, "repeats": 1}).json()["id"]  # one worker: waits
    wait_for(client, exp_id, lambda r: r["status"] == "running" and r["done"] >= 1)
    assert client.get(f"/api/experiments/{exp_id}/results").status_code == 409  # still running
    assert client.delete(f"/api/experiments/{queued}").json()["status"] == "cancelled"  # queued: at once
    assert client.delete(f"/api/experiments/{exp_id}").json()["status"] == "cancelling"
    final = wait(client, exp_id)
    assert final["status"] == "cancelled" and 1 <= final["done"] < final["total"]
    assert client.get(f"/api/experiments/{queued}").json()["status"] == "cancelled"


def test_not_found_and_bad_ids(client: TestClient) -> None:
    missing = "e_" + "0" * 32
    for path in ("", "/results", "/report.pdf", "/export.zip", "/events"):
        assert client.get(f"/api/experiments/{missing}{path}").status_code == 404
    assert client.delete(f"/api/experiments/{missing}").status_code == 404
    assert client.get("/api/experiments/../../etc").status_code == 404
    assert client.get("/api/experiments/e_nothex").status_code == 422


def test_queue_limit(settings) -> None:  # type: ignore[no-untyped-def]
    with TestClient(create_app(replace(settings, max_queued=0))) as c:
        r = c.post("/api/experiments", json={"dataset_id": "heart_disease", **TINY})
        assert r.status_code == 429 and "Too many runs" in r.json()["detail"]


def test_interrupted_runs_fail_on_startup(settings) -> None:  # type: ignore[no-untyped-def]
    settings.data_dir.mkdir(parents=True)
    db.add_experiment(settings.db_url, "e_" + "1" * 32, {"x": 1}, 3, 10)
    db.set_experiment(settings.db_url, "e_" + "1" * 32, status="running")
    with TestClient(create_app(settings)) as c:
        row = c.get("/api/experiments/e_" + "1" * 32).json()
    assert row["status"] == "failed" and "restarted" in row["error"]


def test_history_can_be_disabled(settings) -> None:  # type: ignore[no-untyped-def]
    with TestClient(create_app(replace(settings, expose_history=False))) as c:
        assert c.get("/api/experiments").status_code == 404


def test_stream_cap(settings) -> None:  # type: ignore[no-untyped-def]
    settings.data_dir.mkdir(parents=True)
    db.add_experiment(settings.db_url, "e_" + "2" * 32, {"x": 1}, 1, 1)
    with TestClient(create_app(replace(settings, max_streams=0))) as c:
        db.set_experiment(settings.db_url, "e_" + "2" * 32, status="done")
        assert c.get("/api/experiments/e_" + "2" * 32 + "/events").status_code == 429
