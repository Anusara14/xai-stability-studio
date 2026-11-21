from __future__ import annotations

import json
from dataclasses import replace

from app.main import create_app
from app.settings import REPO
from fastapi.testclient import TestClient


def test_security_headers(client: TestClient) -> None:
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
    assert "default-src 'none'" in h["content-security-policy"]
    assert "content-security-policy" not in client.get("/docs").headers  # Swagger UI needs its scripts


def test_cors_only_for_frontend_origin(client: TestClient) -> None:
    ok = client.options(
        "/api/datasets", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"}
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    evil = client.options(
        "/api/datasets", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert "access-control-allow-origin" not in evil.headers


def test_rate_limit_on_writes(settings) -> None:  # type: ignore[no-untyped-def]
    with TestClient(create_app(replace(settings, rate_limit_per_min=2))) as c:
        body = {"dataset_id": "heart_disease", "missing": 0.1}
        codes = [c.post("/api/degrade/preview", json=body).status_code for _ in range(3)]
        assert codes == [200, 200, 429]
        assert c.get("/api/health").status_code == 200  # reads are not limited


def test_study_results_match_summary_file(client: TestClient) -> None:
    """Accuracy check (master prompt §7): the API serves the engine's summary.json unchanged."""
    r = client.get("/api/study/results").json()
    on_disk = json.loads((REPO / "study" / "results" / "summary.json").read_text(encoding="utf-8"))
    assert r["summary"] == on_disk
    assert [h["id"] for h in r["summary"]["hypotheses"]] == ["H1", "H2", "H3"]
    assert "explanations" not in r
    assert "breast_cancer" in client.get("/api/study/results", params={"explanations": True}).json()["explanations"]


def test_study_missing(settings, tmp_path) -> None:  # type: ignore[no-untyped-def]
    with TestClient(create_app(replace(settings, study_dir=tmp_path / "none"))) as c:
        assert c.get("/api/study/results").status_code == 404
        assert c.get("/api/health").json()["study_available"] is False


def test_openapi_documents_every_endpoint(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    expected = {
        "/api/health",
        "/api/datasets",
        "/api/datasets/upload",
        "/api/datasets/{dataset_id}/profile",
        "/api/degrade/preview",
        "/api/experiments",
        "/api/experiments/estimate",
        "/api/experiments/{exp_id}",
        "/api/experiments/{exp_id}/events",
        "/api/experiments/{exp_id}/results",
        "/api/study/results",
        "/api/experiments/{exp_id}/report.pdf",
        "/api/experiments/{exp_id}/export.zip",
    }
    assert expected <= set(paths)
    for p in expected:
        for op in paths[p].values():
            assert op.get("summary"), p
