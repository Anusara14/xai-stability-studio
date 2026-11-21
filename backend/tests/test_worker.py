"""The worker function in-process (the API tests run it in a child process, invisible to coverage)."""

from __future__ import annotations

import json

from app import db
from app.jobs import run_experiment

BODY = {
    "dataset_id": "heart_disease",
    "models": ["LR", "DT"],
    "scenarios": [{"missing": 0.2, "mechanism": "MAR"}],
    "repeats": 2,
    "n_local": 5,
    "lime_samples": 100,
    "tune": True,
}


def _add(settings, exp_id: str, body: dict) -> None:  # type: ignore[no-untyped-def]
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    db.add_experiment(settings.db_url, exp_id, body, 4, 10)


def test_worker_success_with_tuning(settings) -> None:  # type: ignore[no-untyped-def]
    exp = "e_" + "a" * 32
    _add(settings, exp, BODY)
    assert run_experiment(exp, settings) == "done"
    row = db.get_experiment(settings.db_url, exp)
    assert row and row["status"] == "done" and row["done"] == 4
    req = json.loads((settings.runs / exp / "request.json").read_text())
    assert set(req["tuned"]) == {"LR", "DT"} and req["notes"]["dropped_rows"] == 0
    s = json.loads((settings.runs / exp / "summary.json").read_text(encoding="utf-8"))
    assert s["meta"]["scenarios"] == ["S0_baseline", "C1_miss20_MAR"] and s["meta"]["mar_drivers"]["heart_disease"]
    assert (settings.runs / exp / "ui" / "instances.json").exists()


def test_worker_skips_cancelled_and_stops_when_cancelling(settings, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    exp = "e_" + "b" * 32
    _add(settings, exp, BODY)
    db.set_experiment(settings.db_url, exp, status="cancelled")
    assert run_experiment(exp, settings) == "cancelled"  # never started
    exp2 = "e_" + "c" * 32
    _add(settings, exp2, {**BODY, "tune": False})
    import app.jobs as jobs

    real = jobs.run_job
    calls = []

    def one_then_cancel(*a, **k):  # type: ignore[no-untyped-def]
        calls.append(1)
        db.set_experiment(settings.db_url, exp2, status="cancelling")
        return real(*a, **k)

    monkeypatch.setattr(jobs, "run_job", one_then_cancel)
    assert run_experiment(exp2, settings) == "cancelled"
    row = db.get_experiment(settings.db_url, exp2)
    assert row and row["status"] == "cancelled" and len(calls) == 1 and row["done"] == 1


def test_worker_reports_failures_briefly(settings) -> None:  # type: ignore[no-untyped-def]
    exp = "e_" + "d" * 32
    _add(settings, exp, {**BODY, "dataset_id": "u_" + "0" * 32, "target": {"column": "y", "threshold": 1}})
    assert run_experiment(exp, settings) == "failed"
    row = db.get_experiment(settings.db_url, exp)
    assert row and row["error"] == "Dataset not found."


def test_cancel_during_analysis_finishes_as_done(settings, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import app.jobs as jobs

    exp = "e_" + "e" * 32
    _add(settings, exp, {**BODY, "tune": False, "repeats": 1})
    real = jobs.analyze

    def late_cancel(*a, **k):  # type: ignore[no-untyped-def]
        db.set_experiment(settings.db_url, exp, status="cancelling")  # after the last check
        return real(*a, **k)

    monkeypatch.setattr(jobs, "analyze", late_cancel)
    assert run_experiment(exp, settings) == "done"
    assert db.get_experiment(settings.db_url, exp)["status"] == "done"  # never stranded in "cancelling"


def test_internal_errors_do_not_leak(settings, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import app.jobs as jobs

    def boom(*a, **k):  # type: ignore[no-untyped-def]
        raise FileNotFoundError(r"C:\\secret\\server\\path.csv")

    monkeypatch.setattr(jobs, "run_job", boom)
    exp = "e_" + "f" * 32
    _add(settings, exp, {**BODY, "tune": False})
    assert run_experiment(exp, settings) == "failed"
    err = db.get_experiment(settings.db_url, exp)["error"]
    assert "secret" not in err and "internal error" in err


def test_runner_marks_crashed_workers_and_rebuilds_pool(settings) -> None:  # type: ignore[no-untyped-def]
    from concurrent.futures import Future
    from concurrent.futures.process import BrokenProcessPool

    from app.jobs import JobRunner

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    runner = JobRunner(settings)
    try:
        exp = "e_" + "9" * 32
        _add(settings, exp, BODY)
        db.set_experiment(settings.db_url, exp, status="running")
        fut: Future[str] = Future()
        fut.set_exception(BrokenProcessPool("worker died"))
        runner.futures[exp] = fut
        runner._finished(exp, fut)
        row = db.get_experiment(settings.db_url, exp)
        assert row["status"] == "failed" and "stopped unexpectedly" in row["error"] and exp not in runner.futures

        calls = {"n": 0}
        real_submit = runner.pool.submit

        def broken_once(*a, **k):  # type: ignore[no-untyped-def]
            calls["n"] += 1
            raise BrokenProcessPool("broken")

        runner.pool.submit = broken_once  # type: ignore[method-assign]
        old_pool = runner.pool
        exp2 = "e_" + "8" * 32
        _add(settings, exp2, {**BODY, "tune": False, "repeats": 1})
        runner.submit(exp2)
        assert runner.pool is not old_pool and calls["n"] == 1 and exp2 in runner.futures
        assert real_submit is not None
    finally:
        runner.shutdown()
    assert db.get_experiment(settings.db_url, "e_" + "8" * 32)["status"] in ("failed", "done")
