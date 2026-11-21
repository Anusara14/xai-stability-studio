from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from xaistab import experiment as E
from xaistab.config import Scenario
from xaistab.data import Dataset

from .conftest import small_cfg

DETERMINISM = """
import json, sys, warnings
warnings.filterwarnings("ignore")
from xaistab.config import Scenario, StudyConfig
from xaistab.data import load_benchmark
from xaistab.experiment import run_job
cfg = StudyConfig(n_local=5, lime_samples=60, lime_floor_runs=1, perm_repeats=2, tune=False)
ds = load_benchmark("iris", sys.argv[1])
r = run_job(ds, 3, Scenario("c", missing=0.2, noise=0.2, family="combined", level=20), 8, 1, cfg)
r.pop("seconds"); r.pop("time")
print(json.dumps(r, sort_keys=True))
"""


def test_same_seed_same_result_across_processes(raw_dir: Path) -> None:
    outs = [
        subprocess.run(
            [sys.executable, "-c", DETERMINISM, str(raw_dir)], capture_output=True, text=True, check=True
        ).stdout
        for _ in range(2)
    ]
    assert outs[0] == outs[1] and len(outs[0]) > 100


def test_seeds_and_local_indices() -> None:
    a = E.job_seed(0, 1, 2).random(3)
    assert np.allclose(a, E.job_seed(0, 1, 2).random(3))
    assert not np.allclose(a, E.job_seed(1, 1, 2).random(3))
    li = E.local_indices(50, 10, 3)
    assert li.tolist() == E.local_indices(50, 10, 3).tolist() and len(set(li)) == 10
    assert len(E.local_indices(5, 10, 0)) == 5
    assert E.benchmark_index("breast_cancer") == 0 and E.benchmark_index("iris") == 3


def test_run_job_structure(iris: Dataset, tmp_path: Path) -> None:
    cfg = small_cfg(tmp_path)
    base = E.run_job(iris, 3, cfg.scenarios[0], 0, 0, cfg)
    assert set(base["perf"]) == set(cfg.models)
    assert {"LR-coef", "DT-imp", "EBM", "RF-SHAP", "XGB-SHAP", "RF-LIME", "XGB-LIME", "RF-LIME#r1"} <= set(base["glob"])
    assert {f"PI-{m}" for m in cfg.models} <= set(base["glob"])
    assert "DT-imp" not in base["loc"]
    for v in base["glob"].values():
        assert abs(sum(v) - 1) < 1e-9 or sum(v) == 0
    assert set(base["floor"]["refit"]["glob"]) >= {"EBM", "RF-SHAP"}
    deg = E.run_job(iris, 3, cfg.scenarios[1], 1, 0, cfg)
    assert deg["local_idx"] == base["local_idx"]  # same instances for baseline and degraded
    assert not any("#r" in k for k in deg["glob"]) and deg["floor"]["refit"]["glob"] == {}
    mar = E.run_job(iris, 3, Scenario("m", missing=0.2, mechanism="MAR"), 2, 0, cfg)
    assert mar["mar_driver"] in iris.features


def test_fingerprint_changes_with_settings(tmp_path: Path) -> None:
    a = small_cfg(tmp_path)
    assert E.fingerprint(a, None) == E.fingerprint(small_cfg(tmp_path, repeats=5, n_jobs=4), None)
    assert E.fingerprint(a, None) != E.fingerprint(small_cfg(tmp_path, n_local=7), None)
    assert E.fingerprint(a, None) != E.fingerprint(a, {"iris": {"LR": {"params": {"C": 1}}}})


def test_run_study_resumes(tmp_path: Path) -> None:
    cfg = small_cfg(tmp_path, repeats=1, models=("LR", "DT"))
    seen: list[tuple[int, int]] = []
    paths = E.run_study(cfg, None, lambda d, t: seen.append((d, t)))
    assert len(paths) == 3 and seen[-1] == (3, 3)
    mtimes = {p: p.stat().st_mtime_ns for p in paths}
    again = E.run_study(cfg)
    assert {p: p.stat().st_mtime_ns for p in again} == mtimes  # cached, not recomputed
    R = E.load_results(paths)
    assert ("iris", "S0_baseline", 0) in R and json.loads(paths[0].read_text())["dataset"] == "iris"
    assert not list(paths[0].parent.glob("*.tmp"))


def test_scenario_seed_is_order_free(iris: Dataset, tmp_path: Path) -> None:
    assert E.scenario_seed("S3_miss20") == 3 and E.scenario_seed("custom") == E.scenario_seed("custom") >= 1000
    cfg = small_cfg(tmp_path)
    s = Scenario("S3_miss20", missing=0.2, family="missing", level=20)
    a = E.run_job(iris, 3, s, 1, 0, cfg)
    b = E.run_job(iris, 3, s, 2, 0, cfg)  # same scenario at another position in a config
    assert a["missing_rate"] == b["missing_rate"] and a["glob"] == b["glob"]


def test_tune_per_model_and_settings(tmp_path: Path) -> None:
    from xaistab.cli import tune

    t = tune(small_cfg(tmp_path, models=("LR",), cv_folds=3))
    assert set(t["iris"]) == {"LR"} and t["iris"]["LR"]["folds"] == 3
    t2 = tune(small_cfg(tmp_path, models=("LR", "DT"), cv_folds=3))
    assert set(t2["iris"]) == {"LR", "DT"} and t2["iris"]["LR"] == t["iris"]["LR"]  # LR reused
    t3 = tune(small_cfg(tmp_path, models=("LR",), cv_folds=4))
    assert t3["iris"]["LR"]["folds"] == 4  # retuned under new settings
