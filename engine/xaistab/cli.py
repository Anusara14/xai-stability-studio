"""Command line: `xaistab tune|run|analyze --config study/config.yaml` (master prompt §4)."""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path
from typing import Any

from tqdm import tqdm

from .config import StudyConfig, load_config
from .data import load_benchmark
from .experiment import fingerprint, load_results, run_study
from .report_data import analyze
from .tuning import tune_dataset


def tuned_path(cfg: StudyConfig) -> Path:
    return Path(cfg.results_dir) / "tuned_params.json"


def tune(cfg: StudyConfig, force: bool = False) -> dict[str, Any]:
    path = tuned_path(cfg)
    have: dict[str, Any] = json.loads(path.read_text(encoding="utf-8")) if path.exists() and not force else {}
    setting = {"folds": cfg.cv_folds, "test_size": cfg.test_size}
    for d in cfg.datasets:
        cur = have.setdefault(d, {})
        todo = tuple(m for m in cfg.models if {k: cur.get(m, {}).get(k) for k in setting} != setting)
        if todo:  # tune each missing (dataset, model), or one tuned under other settings
            print(f"tuning {d}: {', '.join(todo)} ...", flush=True)
            new = tune_dataset(load_benchmark(d, cfg.raw_dir), todo, cfg.cv_folds, cfg.n_jobs, cfg.test_size)
            cur.update({m: {**v, **setting} for m, v in new.items()})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(have, indent=2), encoding="utf-8")
    return {d: {m: have[d][m] for m in cfg.models} for d in cfg.datasets}


def run(cfg: StudyConfig) -> dict[str, Any] | None:
    tuned = tune(cfg) if cfg.tune else None
    sub = tuned
    bar = tqdm(total=len(cfg.datasets) * len(cfg.scenarios) * cfg.repeats, unit="job")

    def tick(done: int, total: int) -> None:
        bar.n = done
        bar.refresh()

    run_study(cfg, sub, tick)
    bar.close()
    return sub


def do_analyze(cfg: StudyConfig) -> dict[str, Any]:
    tuned = None
    if cfg.tune:
        all_t = json.loads(tuned_path(cfg).read_text(encoding="utf-8"))
        tuned = {d: {m: all_t[d][m] for m in cfg.models} for d in cfg.datasets}
    cache = Path(cfg.cache_dir) / fingerprint(cfg, tuned)
    paths = sorted(cache.glob("*.json"))
    want = {f"{d}__{s.name}__{r}.json" for d in cfg.datasets for s in cfg.scenarios for r in range(cfg.repeats)}
    paths = [p for p in paths if p.name in want]
    if len(paths) < len(want):
        raise SystemExit(f"{len(want) - len(paths)} jobs missing in {cache}; run `xaistab run` first")
    return analyze(load_results(paths), cfg, tuned)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="xaistab", description="Explanation-stability study engine")
    ap.add_argument("command", choices=["tune", "run", "analyze", "all"])
    ap.add_argument("--config", default="study/config.yaml")
    ap.add_argument("--force-tune", action="store_true")
    a = ap.parse_args(argv)
    warnings.filterwarnings("ignore", category=UserWarning)
    cfg = load_config(a.config)
    if a.command == "tune":
        tune(cfg, a.force_tune)
    if a.command in ("run", "all"):
        run(cfg)
    if a.command in ("analyze", "all"):
        s = do_analyze(cfg)
        for h in s.get("hypotheses", []):
            print(f"{h['id']}: {h['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
