"""One job = (dataset, scenario, repeat): degrade -> preprocess -> fit -> explain
(proposal §17.1 workflow). Results are JSON so a cache is safe to read back (never pickle)."""

from __future__ import annotations

import hashlib
import json
import time
import zlib
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
from joblib import Parallel, delayed

from . import __version__, explain, models
from .config import CONFIG_MODEL, DEFAULT_SCENARIOS, Scenario, StudyConfig
from .data import BENCHMARKS, Dataset, load_benchmark, split
from .degrade import choose_mar_driver, degrade, missing_rate
from .metrics import performance
from .preprocess import build_preprocessor, feature_groups

REFIT_OFFSET = 10_000  # model seed offset for the S0 refit floor
LIME_SEED_BASE = 100  # LIME seed = repeat * 100 + run


def scenario_seed(name: str) -> int:
    """Stable per-scenario seed index: the catalogue position for S0–S11, otherwise a CRC32 of
    the name. A scenario keeps its noise stream however a config orders or subsets scenarios."""
    names = [s.name for s in DEFAULT_SCENARIOS]
    return names.index(name) if name in names else 1000 + zlib.crc32(name.encode()) % 1_000_000


def job_seed(ds_idx: int, scen_idx: int, repeat: int) -> np.random.Generator:
    """Integer-only seeding (master prompt §2.7: never Python hash())."""
    return np.random.default_rng(np.random.SeedSequence([ds_idx, scen_idx, repeat]))


def local_indices(n_test: int, n_local: int, repeat: int) -> np.ndarray:
    """Fixed test instances for local stability: same for baseline and degraded runs."""
    rng = np.random.default_rng(np.random.SeedSequence([repeat, 7]))
    return np.sort(rng.choice(n_test, size=min(n_local, n_test), replace=False))


def _explain_model(
    name: str,
    est: Any,
    A: np.ndarray,
    B: np.ndarray,
    li: np.ndarray,
    groups: np.ndarray,
    n_feat: int,
    cfg: StudyConfig,
    repeat: int,
    lime_runs: int,
) -> tuple[dict[str, list[Any]], dict[str, list[Any]], dict[str, float]]:
    glob: dict[str, list[Any]] = {}
    loc: dict[str, list[Any]] = {}
    secs: dict[str, float] = {}
    t = time.perf_counter()
    if name in ("LR", "DT", "EBM"):
        key = {"LR": "LR-coef", "DT": "DT-imp", "EBM": "EBM"}[name]
        g, lo = explain.builtin(name, est, B[li])
        glob[key] = explain.to_feature_space(g, groups, n_feat).tolist()
        if lo is not None:
            loc[key] = explain.to_feature_space(lo, groups, n_feat).tolist()
        secs[key] = time.perf_counter() - t
        return glob, loc, secs
    g, lo = explain.tree_shap(est, B, li)
    glob[f"{name}-SHAP"] = explain.to_feature_space(g, groups, n_feat).tolist()
    loc[f"{name}-SHAP"] = explain.to_feature_space(lo, groups, n_feat).tolist()
    secs[f"{name}-SHAP"] = time.perf_counter() - t
    for r in range(lime_runs):
        t = time.perf_counter()
        W = explain.lime_local(est, A, B[li], repeat * LIME_SEED_BASE + r, cfg.lime_samples)
        key = f"{name}-LIME" if r == 0 else f"{name}-LIME#r{r}"
        glob[key] = explain.to_feature_space(np.abs(W).mean(axis=0), groups, n_feat).tolist()
        loc[key] = explain.to_feature_space(W, groups, n_feat).tolist()
        secs[key] = time.perf_counter() - t
    return glob, loc, secs


def run_job(
    ds: Dataset,
    ds_idx: int,
    scenario: Scenario,
    scen_idx: int,
    repeat: int,
    cfg: StudyConfig,
    tuned: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run every configured model on one degraded training set; test set stays clean."""
    t0 = time.perf_counter()
    rng = job_seed(ds_idx, scenario_seed(scenario.name), repeat)
    Xtr, Xte, ytr, yte = split(ds, repeat, cfg.test_size)
    driver = choose_mar_driver(Xtr, ytr, ds.noise_cols or ds.numeric) if scenario.mechanism == "MAR" else None
    Xtr_d = degrade(Xtr, scenario, ds.noise_cols, rng, driver)
    pre = build_preprocessor(ds, scenario.imputer).fit(Xtr_d)
    A, B = pre.transform(Xtr_d), pre.transform(Xte)
    groups, n_feat = feature_groups(pre, ds.features), len(ds.features)
    li = local_indices(len(B), cfg.n_local, repeat)
    is_base = scen_idx == 0
    res: dict[str, Any] = {
        "dataset": ds.name,
        "scenario": scenario.name,
        "repeat": repeat,
        "features": ds.features,
        "n_train": len(Xtr),
        "n_test": len(Xte),
        "local_idx": li.tolist(),
        "mar_driver": driver,
        "missing_rate": missing_rate(Xtr_d),
        "perf": {},
        "pred_local": {},
        "glob": {},
        "loc": {},
        "time": {},
        "floor": {"refit": {"glob": {}, "loc": {}, "pred_local": {}}},
    }
    for name in cfg.models:
        params = (tuned or {}).get(name, {}).get("params")
        t = time.perf_counter()
        est = models.fit(name, models.make_model(name, params, repeat, ytr), A, ytr)
        res["time"][f"{name}_fit"] = time.perf_counter() - t
        proba = est.predict_proba(B)[:, 1]
        res["perf"][name] = performance(yte, proba)
        res["pred_local"][name] = (proba[li] >= 0.5).astype(int).tolist()
        lime_runs = 1 + (cfg.lime_floor_runs if is_base else 0)
        g, lo, secs = _explain_model(name, est, A, B, li, groups, n_feat, cfg, repeat, lime_runs)
        res["glob"].update(g)
        res["loc"].update(lo)
        res["time"].update({f"{k}_explain": v for k, v in secs.items()})
        t = time.perf_counter()
        res["glob"][f"PI-{name}"] = explain.permutation(pre, est, Xte, yte, cfg.perm_repeats, repeat).tolist()
        res["time"][f"PI-{name}_explain"] = time.perf_counter() - t
        if is_base and cfg.refit_floor:
            est2 = models.fit(name, models.make_model(name, params, repeat + REFIT_OFFSET, ytr), A, ytr)
            g2, lo2, _ = _explain_model(name, est2, A, B, li, groups, n_feat, cfg, repeat, 1)
            fl = res["floor"]["refit"]
            fl["glob"].update(g2)
            fl["loc"].update(lo2)
            fl["pred_local"][name] = (est2.predict_proba(B[li])[:, 1] >= 0.5).astype(int).tolist()
    res["seconds"] = time.perf_counter() - t0
    return res


# ---------------------------------------------------------------- study orchestration
def job_key(dataset: str, scenario: str, repeat: int) -> str:
    return f"{dataset}__{scenario}__{repeat}"


def benchmark_index(name: str) -> int:
    """Seed index of a benchmark: fixed by the catalogue, not by the order in a config."""
    return list(BENCHMARKS).index(name)


def fingerprint(cfg: StudyConfig, tuned: dict[str, Any] | None) -> str:
    """Hash of every setting that changes a job's output. Cache folders are keyed by it, so a
    changed setting can never silently reuse stale jobs."""
    keep = {
        k: v
        for k, v in asdict(cfg).items()
        if k not in ("datasets", "repeats", "n_jobs", "raw_dir", "cache_dir", "results_dir")
    }
    blob = json.dumps({"cfg": keep, "tuned": tuned, "engine": __version__}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def _cached_job(
    cache: Path,
    ds_name: str,
    ds_idx: int,
    scen: Scenario,
    scen_idx: int,
    repeat: int,
    cfg: StudyConfig,
    tuned: dict[str, Any] | None,
) -> str:
    path = cache / f"{job_key(ds_name, scen.name, repeat)}.json"
    if not path.exists():
        ds = load_benchmark(ds_name, cfg.raw_dir)
        res = run_job(ds, ds_idx, scen, scen_idx, repeat, cfg, tuned)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(res), encoding="utf-8")
        tmp.replace(path)  # atomic: an interrupted job never leaves a half file
    return path.name


def run_study(
    cfg: StudyConfig,
    tuned: dict[str, dict[str, Any]] | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> list[Path]:
    """Run all jobs in parallel, skipping cached ones (resumable)."""
    cache = Path(cfg.cache_dir) / fingerprint(cfg, tuned)
    cache.mkdir(parents=True, exist_ok=True)
    jobs = [
        (d, benchmark_index(d), s, si, r)
        for r in range(cfg.repeats)
        for d in cfg.datasets
        for si, s in enumerate(cfg.scenarios)
    ]
    out = Parallel(n_jobs=cfg.n_jobs, return_as="generator_unordered")(
        delayed(_cached_job)(cache, d, di, s, si, r, cfg, (tuned or {}).get(d)) for d, di, s, si, r in jobs
    )
    names = []
    for done, name in enumerate(out, start=1):
        names.append(name)
        if progress:
            progress(done, len(jobs))
    return sorted(cache / n for n in names)  # stable order, independent of completion order


def load_results(paths: list[Path]) -> dict[tuple[str, str, int], dict[str, Any]]:
    R: dict[tuple[str, str, int], dict[str, Any]] = {}
    for p in paths:
        r = json.loads(Path(p).read_text(encoding="utf-8"))
        R[(r["dataset"], r["scenario"], r["repeat"])] = r
    return R


__all__ = ["CONFIG_MODEL", "job_key", "load_results", "run_job", "run_study"]
