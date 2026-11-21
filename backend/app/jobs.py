"""Custom experiment runs in a separate worker process pool — never in the request thread
(master prompt §5). The worker calls the same engine functions as the benchmark study."""

from __future__ import annotations

import json
import logging
import multiprocessing as mp
import warnings
from concurrent.futures import Future, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from typing import Any

from xaistab.config import Scenario, StudyConfig
from xaistab.data import split
from xaistab.experiment import benchmark_index, run_job
from xaistab.report_data import analyze
from xaistab.tuning import tune_dataset

from . import db
from .schemas import ExperimentIn, ScenarioIn
from .settings import Settings

log = logging.getLogger("xss.jobs")
CUSTOM_DS_INDEX = 99  # seed index for uploaded tables (benchmarks use their catalogue index)
CUSTOM_PERM_REPEATS = 5
MAX_ERROR_CHARS = 300


class Cancelled(Exception):
    pass


def scenario_from(i: int, sc: ScenarioIn) -> Scenario:
    """Name and classify a custom scenario so curves and tables group it correctly."""
    parts = []
    if sc.missing:
        parts.append(f"miss{round(sc.missing * 100):02d}")
    if sc.noise:
        parts.append(f"noise{round(sc.noise * 100):02d}")
    if sc.mechanism == "MAR":
        family = "mar"
    elif sc.imputer == "knn":
        family = "knn"
    elif sc.missing and sc.noise:
        family = "combined"
    else:
        family = "missing" if sc.missing else "noise"
    suffix = ("_MAR" if sc.mechanism == "MAR" else "") + ("_KNN" if sc.imputer == "knn" else "")
    return Scenario(
        name=f"C{i}_{'_'.join(parts)}{suffix}",
        missing=sc.missing,
        noise=sc.noise,
        mechanism=sc.mechanism,
        imputer=sc.imputer,
        family=family,
        level=round(max(sc.missing, sc.noise) * 100, 1),
    )


def study_config(req: ExperimentIn, run_dir: Path, raw_dir: Path) -> StudyConfig:
    return StudyConfig(
        datasets=(req.dataset_id,),
        scenarios=(Scenario("S0_baseline"), *[scenario_from(i + 1, s) for i, s in enumerate(req.scenarios)]),
        repeats=req.repeats,
        models=tuple(req.models),
        n_local=req.n_local,
        lime_samples=req.lime_samples,
        lime_floor_runs=1,
        perm_repeats=CUSTOM_PERM_REPEATS,
        tune=req.tune,
        cv_folds=3,
        n_jobs=1,
        raw_dir=str(raw_dir),
        cache_dir=str(run_dir / "cache"),
        results_dir=str(run_dir),
    )


def _check(url: str, exp_id: str) -> None:
    row = db.get_experiment(url, exp_id)
    if row is None or row["status"] == "cancelling":
        raise Cancelled


def _instances(ds: Any, local_idx: list[int], limit: int = 20) -> dict[str, Any]:
    """Feature values of the fixed local instances (repeat 0) for the instance picker."""
    _, Xte, _, yte = split(ds, 0)
    rows = Xte.iloc[local_idx[:limit]]
    return {
        "features": ds.features,
        "rows": [
            {
                "index": int(i),
                "label": int(yte[i]),
                "values": [None if v != v else (v if isinstance(v, str) else round(float(v), 4)) for v in r],
            }
            for i, r in zip(local_idx[:limit], rows.itertuples(index=False), strict=True)
        ],
    }


def run_experiment(exp_id: str, settings: Settings) -> str:
    """Worker entry point. Returns the final status."""
    from .services.datasets import load  # local import: keeps the parent's import graph small

    warnings.filterwarnings("ignore")
    url = settings.db_url
    if not db.set_experiment(url, exp_id, only_if=("queued",), status="running"):
        return "cancelled"
    try:
        row = db.get_experiment(url, exp_id)
        assert row is not None
        req = ExperimentIn.model_validate(row["request"])
        run_dir = settings.runs / exp_id
        run_dir.mkdir(parents=True, exist_ok=True)
        ds, notes = load(settings, req.dataset_id, req.target)
        cfg = study_config(req, run_dir, settings.raw_dir)
        ds_idx = (
            benchmark_index(req.dataset_id)
            if req.dataset_id in ("breast_cancer", "heart_disease", "wine_quality")
            else CUSTOM_DS_INDEX
        )
        tuned = tune_dataset(ds, cfg.models, cfg.cv_folds, 1, cfg.test_size) if cfg.tune else None
        (run_dir / "request.json").write_text(
            json.dumps({"request": row["request"], "notes": notes, "tuned": tuned}, indent=2)
        )
        R: dict[tuple[str, str, int], dict[str, Any]] = {}
        done = 0
        for rep in range(cfg.repeats):
            for si, sc in enumerate(cfg.scenarios):
                _check(url, exp_id)
                res = run_job(ds, ds_idx, sc, si, rep, cfg, tuned)
                R[(ds.name, sc.name, rep)] = res
                done += 1
                db.set_experiment(url, exp_id, done=done)
        _check(url, exp_id)
        analyze(R, cfg, {ds.name: tuned} if tuned else None, figures=True)
        first = R[(ds.name, "S0_baseline", 0)]
        (run_dir / "ui" / "instances.json").write_text(json.dumps(_instances(ds, first["local_idx"])))
        # A cancel that arrives during the final analysis is too late to save work: finish as done
        # (also from "cancelling"), so the row can never be stranded in a non-terminal state.
        db.set_experiment(url, exp_id, only_if=("running", "cancelling"), status="done")
        return "done"
    except Cancelled:
        db.set_experiment(url, exp_id, status="cancelled")
        return "cancelled"
    except Exception as e:  # report a short reason to the user; full trace to the log
        log.exception("experiment %s failed", exp_id)
        # Our own validation errors (HTTPException) are written for users; anything else may contain
        # server paths, so the user sees a generic message and the detail stays in the log.
        msg = getattr(e, "detail", None) or "The run failed because of an internal error. See the server log."
        db.set_experiment(url, exp_id, status="failed", error=str(msg)[:MAX_ERROR_CHARS])
        return "failed"


class JobRunner:
    """Process pool plus the futures of jobs started by this server process."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.futures: dict[str, Future[str]] = {}
        self.pool = self._new_pool()

    def _new_pool(self) -> ProcessPoolExecutor:
        return ProcessPoolExecutor(max_workers=self.settings.workers, mp_context=mp.get_context("spawn"))

    def _finished(self, exp_id: str, fut: Future[str]) -> None:
        """A worker that died (out of memory, killed) never updates its row: mark it failed here."""
        self.futures.pop(exp_id, None)
        if fut.cancelled():
            return
        if fut.exception() is not None:
            log.error("worker for %s died: %r", exp_id, fut.exception())
            db.set_experiment(
                self.settings.db_url,
                exp_id,
                only_if=("queued", "running", "cancelling"),
                status="failed",
                error="The worker process stopped unexpectedly (possibly out of memory).",
            )

    def submit(self, exp_id: str) -> None:
        try:
            fut = self.pool.submit(run_experiment, exp_id, self.settings)
        except BrokenProcessPool:  # a crashed worker breaks the whole pool: start a fresh one
            self.pool.shutdown(wait=False, cancel_futures=True)
            self.pool = self._new_pool()
            fut = self.pool.submit(run_experiment, exp_id, self.settings)
        self.futures[exp_id] = fut
        fut.add_done_callback(lambda f: self._finished(exp_id, f))

    def cancel(self, exp_id: str) -> str:
        """Queued jobs stop at once; running jobs stop before their next engine job."""
        url = self.settings.db_url
        fut = self.futures.get(exp_id)
        if fut is not None and fut.cancel():
            db.set_experiment(url, exp_id, only_if=("queued",), status="cancelled")
            return "cancelled"
        if db.set_experiment(url, exp_id, only_if=("queued",), status="cancelled"):
            return "cancelled"
        db.set_experiment(url, exp_id, only_if=("running",), status="cancelling")
        row = db.get_experiment(url, exp_id)
        return row["status"] if row else "missing"

    def shutdown(self) -> None:
        """Stop workers now and fail this server's unfinished runs (they cannot resume)."""
        for exp_id in list(self.futures):
            db.set_experiment(
                self.settings.db_url,
                exp_id,
                only_if=("queued", "running", "cancelling"),
                status="failed",
                error="Server stopped before the run finished.",
            )
        for p in list(getattr(self.pool, "_processes", {}).values()):  # no public API before Python 3.14
            p.terminate()
        self.pool.shutdown(wait=False, cancel_futures=True)
