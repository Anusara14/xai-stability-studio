from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from .conftest import upload


def test_health(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["study_available"] is True


def test_list_benchmarks(client: TestClient) -> None:
    ids = {d["id"]: d for d in client.get("/api/datasets").json()}
    assert set(ids) == {"breast_cancer", "heart_disease", "wine_quality"}  # iris is debug-only
    assert ids["heart_disease"]["rows"] == 297 and ids["wine_quality"]["licence"] == "CC BY 4.0"


def test_upload_and_profile(client: TestClient) -> None:
    up = upload(client)
    assert up["id"].startswith("u_") and up["rows"] == 200 and len(up["columns"]) == 5
    cols = {c["name"]: c for c in up["columns"]}
    assert cols["group"]["kind"] == "categorical" and cols["outcome"]["values"] == ["no", "yes"]
    assert cols["age"]["values"] is None  # too many distinct values to list
    p = client.get(f"/api/datasets/{up['id']}/profile", params={"target": "outcome", "positive": "yes"}).json()
    assert p["features"] == 4 and sum(p["class_balance"].values()) == 200
    assert "class_balance" not in client.get(f"/api/datasets/{up['id']}/profile").json()
    t = client.get(f"/api/datasets/{up['id']}/profile", params={"target": "age", "threshold": 50}).json()
    assert 50 < t["class_balance"]["positive"] < 150


@pytest.mark.parametrize(
    "data,name,code,msg",
    [
        (b"a,b\n1,2\n", "x.txt", 400, "Only .csv"),
        (b"", "x.csv", 400, "empty"),
        (b"a,b\n1,\x002\n", "x.csv", 400, "binary"),
        ("a,b\n" + "é,1\n" * 40, "x.csv", 400, "UTF-8"),
        (b"a,a\n" + b"1,2\n" * 40, "x.csv", 400, "unique"),
        (b"a,\n" + b"1,2\n" * 40, "x.csv", 400, "header"),
        (b"a,b\n" + b"1,2\n" * 5, "x.csv", 400, "at least 30 rows"),
        (b"a\n" + b"1\n" * 40, "x.csv", 400, "between 2 and"),
        (b'a,b\n"1,2\n', "x.csv", 400, None),
    ],
)
def test_upload_rejections(client: TestClient, data: bytes | str, name: str, code: int, msg: str | None) -> None:
    raw = data.encode("latin-1") if isinstance(data, str) else data
    r = client.post("/api/datasets/upload", files={"file": (name, raw, "text/csv")})
    assert r.status_code == code, r.text
    if msg:
        assert msg in r.json()["detail"]


def test_upload_size_rows_and_width_limits(client: TestClient, settings) -> None:  # type: ignore[no-untyped-def]
    big = b"a,b\n" + b"1234567890,1234567890\n" * (settings.max_upload_bytes // 20)
    assert client.post("/api/datasets/upload", files={"file": ("x.csv", big, "text/csv")}).status_code == 413
    many = b"a,b\n" + b"1,2\n" * (settings.max_rows + 1)
    r = client.post("/api/datasets/upload", files={"file": ("x.csv", many, "text/csv")})
    assert r.status_code == 400 and "rows" in r.json()["detail"]
    wide = (",".join(f"c{i}" for i in range(102)) + "\n" + ("1," * 101 + "1\n") * 40).encode()
    assert client.post("/api/datasets/upload", files={"file": ("x.csv", wide, "text/csv")}).status_code == 400


def test_filename_is_sanitised_and_file_stored_by_random_id(client: TestClient, settings) -> None:  # type: ignore[no-untyped-def]
    up = upload(client, name="../../evil<script>.csv")
    assert "/" not in up["name"] and "<" not in up["name"]
    assert (settings.uploads / f"{up['id']}.csv").exists() and len(list(settings.uploads.iterdir())) == 1


def test_profile_errors(client: TestClient) -> None:
    assert client.get("/api/datasets/u_" + "0" * 32 + "/profile").status_code == 404
    assert client.get("/api/datasets/../etc/profile").status_code == 404
    assert client.get("/api/datasets/notanid/profile").status_code == 422
    up = upload(client)
    r = client.get(f"/api/datasets/{up['id']}/profile", params={"target": "nope"})
    assert r.status_code == 400 and "not in the file" in r.json()["detail"]
    r = client.get(f"/api/datasets/{up['id']}/profile", params={"target": "outcome"})
    assert r.status_code == 400  # text target needs a positive class
    r = client.get(f"/api/datasets/{up['id']}/profile", params={"target": "age", "positive": "1", "threshold": 2})
    assert r.status_code == 422
    b = client.get("/api/datasets/heart_disease/profile").json()
    assert b["features"] == 13 and b["class_balance"]["positive"] > 0


def test_upload_dataset_load_guards(client: TestClient) -> None:
    lots = "x,cat,y\n" + "".join(f"{i},v{i},{i % 2}\n" for i in range(60))
    up = upload(client, lots.encode())
    r = client.get(f"/api/datasets/{up['id']}/profile", params={"target": "y"})
    assert r.status_code == 400 and "categories" in r.json()["detail"]
    rare = "x,y\n" + "".join(f"{i},{1 if i < 3 else 0}\n" for i in range(60))
    up = upload(client, rare.encode())
    r = client.get(f"/api/datasets/{up['id']}/profile", params={"target": "y"})
    assert r.status_code == 400 and "at least 10" in r.json()["detail"]


def test_degrade_preview(client: TestClient) -> None:
    r = client.post(
        "/api/degrade/preview", json={"dataset_id": "heart_disease", "missing": 0.3, "noise": 0.2, "n_rows": 10}
    )
    p = r.json()
    assert r.status_code == 200 and len(p["before"]) == 10 and len(p["after"]) == 10
    assert 0.25 < p["missing_rate"] < 0.35
    cols = p["columns"]
    for i, c in enumerate(cols):  # categorical columns may go missing but are never noised
        if c not in p["noised_columns"]:
            for b, a in zip(p["before"], p["after"], strict=True):
                assert a[i] is None or a[i] == b[i]
    mar = client.post(
        "/api/degrade/preview", json={"dataset_id": "breast_cancer", "missing": 0.2, "mechanism": "MAR"}
    ).json()
    j = mar["columns"].index(mar["mar_driver"])
    assert all(row[j] is not None for row in mar["after"])  # the MAR driver is never masked
    up = upload(client)
    q = client.post(
        "/api/degrade/preview",
        json={"dataset_id": up["id"], "target": {"column": "outcome", "positive": "yes"}, "noise": 0.1},
    )
    assert q.status_code == 200 and any(any(r) for r in q.json()["changed"])
    assert client.post("/api/degrade/preview", json={"dataset_id": "heart_disease", "missing": 0.9}).status_code == 422


def test_hostile_csvs(client: TestClient) -> None:
    inf = b"a,b,y\n" + b"1,inf,0\n" * 20 + b"2,3,1\n" * 20
    r = client.post("/api/datasets/upload", files={"file": ("x.csv", inf, "text/csv")})
    assert r.status_code == 400 and "infinite" in r.json()["detail"]
    wide = ",".join(f"c{i}" for i in range(500_000)).encode() + b"\n1\n"
    r = client.post("/api/datasets/upload", files={"file": ("x.csv", wide, "text/csv")})
    assert r.status_code == 400 and "columns" in r.json()["detail"]
    long_field = b"a" * 200_000 + b",b\n" + b"1,2\n" * 40
    assert client.post("/api/datasets/upload", files={"file": ("x.csv", long_field, "text/csv")}).status_code == 400


def test_oversized_request_rejected_before_parsing(client: TestClient) -> None:
    r = client.post(
        "/api/datasets/upload",
        content=b"x" * 10,
        headers={"content-length": str(50 * 1024 * 1024), "content-type": "multipart/form-data"},
    )
    assert r.status_code == 413


def test_positive_class_that_matches_nothing(client: TestClient) -> None:
    up = upload(client)
    r = client.get(f"/api/datasets/{up['id']}/profile", params={"target": "outcome", "positive": "maybe"})
    assert r.status_code == 400 and "both classes" in r.json()["detail"]


def test_dropped_rows_counts_duplicates_and_missing(client: TestClient, settings) -> None:  # type: ignore[no-untyped-def]
    from app.schemas import TargetSpec
    from app.services.datasets import load

    from .conftest import csv_bytes

    raw = csv_bytes().decode().splitlines()
    data = "\n".join(raw + raw[1:6] + ["1.0,,a,0.1,yes"]).encode()  # 5 duplicates + 1 incomplete row
    up = upload(client, data)
    ds, notes = load(settings, up["id"], TargetSpec(column="outcome", positive="yes"))
    assert notes["dropped_rows"] == 6 and len(ds.X) == 200


def test_retention_sweep(settings) -> None:  # type: ignore[no-untyped-def]
    import os
    import time as t

    from app.main import sweep

    settings.uploads.mkdir(parents=True)
    old, new = settings.uploads / "u_old.csv", settings.uploads / "u_new.csv"
    old.write_text("a"), new.write_text("a")
    past = t.time() - (settings.retention_days + 1) * 86400
    os.utime(old, (past, past))
    assert sweep(settings) == 1 and not old.exists() and new.exists()
