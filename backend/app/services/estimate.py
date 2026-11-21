"""Cost guard (master prompt §5): estimate a custom run's runtime before it starts.

Per-job costs come from the benchmark study's measured timings (study/results/tables/T13_cost.csv)
when present, scaled by training rows, features, local instances and LIME samples."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from ..schemas import Estimate, ExperimentIn

# Fallback seconds per job at the study's reference size (~400 training rows, 30 features).
DEFAULT_FIT = {"LR": 0.02, "DT": 0.01, "EBM": 8.0, "RF": 1.3, "XGB": 0.15}
DEFAULT_SHAP = {"RF": 1.7, "XGB": 0.1}
DEFAULT_LIME = {"RF": 9.0, "XGB": 1.5}  # at 100 instances × 800 samples
DEFAULT_PI = {"LR": 2.9, "DT": 2.8, "EBM": 3.1, "RF": 13.0, "XGB": 3.1}  # at 10 permutation repeats
REF_ROWS, REF_FEATS, REF_LIME = 400, 30, 100 * 800
PERM_REPEATS = 5  # custom runs use 5 permutation repeats
STARTUP_S = 15  # worker process start and library import
WARN_S = 300


@lru_cache(maxsize=2)
def measured(study_dir: Path) -> dict[str, dict[str, float]]:
    fit, shap, lime, pi = dict(DEFAULT_FIT), dict(DEFAULT_SHAP), dict(DEFAULT_LIME), dict(DEFAULT_PI)
    path = study_dir / "tables" / "T13_cost.csv"
    if path.exists():
        t = pd.read_csv(path).set_index("cfg")
        for m, c in {"LR": "LR-coef", "DT": "DT-imp", "EBM": "EBM", "RF": "RF-SHAP", "XGB": "XGB-SHAP"}.items():
            if c in t.index:
                fit[m] = float(t.loc[c, "fit_s"])
        for m in ("RF", "XGB"):
            if f"{m}-SHAP" in t.index:
                shap[m] = float(t.loc[f"{m}-SHAP", "explain_s"])
            if f"{m}-LIME" in t.index:
                lime[m] = float(t.loc[f"{m}-LIME", "explain_s"])
        for m in fit:
            if f"PI-{m}" in t.index:
                pi[m] = float(t.loc[f"PI-{m}", "explain_s"])
    return {"fit": fit, "shap": shap, "lime": lime, "pi": pi}


def estimate(req: ExperimentIn, n_rows: int, n_features: int, study_dir: Path) -> Estimate:
    c = measured(study_dir)
    rows = max(n_rows * 0.7 / REF_ROWS, 0.05)
    feats = max(n_features / REF_FEATS, 0.1)
    lime = req.n_local * req.lime_samples / REF_LIME
    per_job = 0.0
    for m in req.models:
        per_job += c["fit"][m] * rows * feats
        per_job += c["pi"][m] * feats * PERM_REPEATS / 10
        if m in ("RF", "XGB"):
            per_job += c["shap"][m] * rows * feats + c["lime"][m] * lime * feats
    jobs = (len(req.scenarios) + 1) * req.repeats
    seconds = per_job * jobs * 1.15  # S0 also runs a refit floor and extra LIME seeds
    if req.tune:
        seconds += sum(c["fit"][m] * rows * feats for m in req.models) * 8 * 3  # ≈8 grid points × 3 folds
    seconds = int(seconds + STARTUP_S)
    warnings = []
    if seconds > WARN_S:
        warnings.append(
            f"This run may take about {seconds // 60} minutes. Fewer repeats, scenarios or models make it faster."
        )
    if "EBM" in req.models and n_rows > 10_000:
        warnings.append("EBM is slow on large tables; consider leaving it out.")
    return Estimate(jobs=jobs, seconds=seconds, warnings=warnings)
