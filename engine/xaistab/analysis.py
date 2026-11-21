"""From job results to tables, tests, hypothesis verdicts and RQ answers
(proposal §18–§19; master prompt §2.5–§2.6; PLAN §3 verdict rules)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from . import metrics as M
from .config import CONFIG_MODEL, CONFIGS

Results = dict[tuple[str, str, int], dict[str, Any]]
BASE = "S0_baseline"
PLANNED_PAIRS = [
    ("EBM", "XGB-SHAP"),
    ("EBM", "RF-SHAP"),
    ("EBM", "XGB-LIME"),
    ("EBM", "RF-LIME"),
    ("LR-coef", "RF-SHAP"),
    ("LR-coef", "XGB-SHAP"),
    ("RF-SHAP", "RF-LIME"),
    ("XGB-SHAP", "XGB-LIME"),
    ("DT-imp", "EBM"),
]
DECOUPLING_VARIANTS = {
    "decoupling": 0.5,
    "decoupling_any": None,
    "decoupling_top1": 0.0,
}  # J3 < 0 never holds: top-1 only
H2_LOW = ["S1_miss05", "S2_miss10", "S5_noise05", "S6_noise10"]
H2_HIGH = ["S3_miss20", "S4_miss30", "S7_noise20", "S9_comb20"]
H2_MARGIN = 0.05
ALPHA = 0.05
STAB_COLS = [
    "dataset",
    "scenario",
    "repeat",
    "cfg",
    "spearman",
    "jaccard5",
    "cosine",
    "local_jaccard3",
    *DECOUPLING_VARIANTS,
]


def model_of(cfg_name: str) -> str:
    return cfg_name.removeprefix("PI-") if cfg_name.startswith("PI-") else CONFIG_MODEL[cfg_name]


# ---------------------------------------------------------------- run-level tables
def compare(g0: list[float], g1: list[float]) -> dict[str, float]:
    a, b = np.asarray(g0), np.asarray(g1)
    return {"spearman": M.spearman(a, b), "jaccard5": M.jaccard_topk(a, b, 5), "cosine": M.cosine(a, b)}


def _local(b: dict[str, Any], r: dict[str, Any], c: str, pred0: list[int], pred1: list[int]) -> dict[str, float]:
    L0, L1 = np.asarray(b["loc"][c]), np.asarray(r["loc"][c])
    out = {"local_jaccard3": float(M.local_jaccard(L0, L1).mean())}
    for col, thr in DECOUPLING_VARIANTS.items():
        out[col] = M.decoupling_rate(np.asarray(pred0), np.asarray(pred1), L0, L1, thr)
    return out


def stability_runs(R: Results) -> pd.DataFrame:
    """One row per (dataset, degraded scenario, repeat, configuration) vs that repeat's S0."""
    rows = []
    for (ds, sc, rep), r in R.items():
        b = R.get((ds, BASE, rep))
        if sc == BASE or b is None:
            continue
        for c in r["glob"]:
            if "#" in c or c not in b["glob"]:
                continue
            row = {"dataset": ds, "scenario": sc, "repeat": rep, "cfg": c, **compare(b["glob"][c], r["glob"][c])}
            if c in r["loc"] and c in b["loc"]:
                m = model_of(c)
                row.update(_local(b, r, c, b["pred_local"][m], r["pred_local"][m]))
            rows.append(row)
    return pd.DataFrame(rows, columns=STAB_COLS)  # fixed columns: global-only runs still have them


def performance_runs(R: Results) -> pd.DataFrame:
    rows = [
        {"dataset": ds, "scenario": sc, "repeat": rep, "model": m, **p, "fit_s": r["time"].get(f"{m}_fit", np.nan)}
        for (ds, sc, rep), r in R.items()
        for m, p in r["perf"].items()
    ]
    P = pd.DataFrame(rows)
    base = P[P.scenario == BASE].set_index(["dataset", "repeat", "model"]).f1
    key = pd.MultiIndex.from_frame(P[["dataset", "repeat", "model"]])
    f0 = base.reindex(key).to_numpy(dtype=float, copy=True)
    f0[f0 == 0] = np.nan  # a zero baseline F1 has no relative drop
    P["f1_drop_pct"] = (f0 - P.f1.to_numpy()) / f0 * 100
    return P


def floor_runs(R: Results) -> pd.DataFrame:
    """Explainer-seed floor (LIME re-run on the same S0 model) and refit floor (same S0 data,
    new model seed). Both compare with the primary S0 explanation."""
    rows = []
    for (ds, sc, rep), r in R.items():
        if sc != BASE:
            continue
        for c in r["glob"]:
            if "#r" in c:
                base_c = c.split("#")[0]
                row = {
                    "dataset": ds,
                    "repeat": rep,
                    "cfg": base_c,
                    "kind": "lime_seed",
                    **compare(r["glob"][base_c], r["glob"][c]),
                }
                row["local_jaccard3"] = float(
                    M.local_jaccard(np.asarray(r["loc"][base_c]), np.asarray(r["loc"][c])).mean()
                )
                rows.append(row)
        fl = r.get("floor", {}).get("refit", {})
        for c, g in fl.get("glob", {}).items():
            row = {"dataset": ds, "repeat": rep, "cfg": c, "kind": "refit", **compare(r["glob"][c], g)}
            if c in fl.get("loc", {}):
                row["local_jaccard3"] = float(M.local_jaccard(np.asarray(r["loc"][c]), np.asarray(fl["loc"][c])).mean())
            rows.append(row)
    return pd.DataFrame(
        rows, columns=["dataset", "repeat", "cfg", "kind", "spearman", "jaccard5", "cosine", "local_jaccard3"]
    )


def cost_runs(R: Results) -> pd.DataFrame:
    rows = []
    for (ds, sc, rep), r in R.items():
        for c in r["glob"]:
            if "#" in c:
                continue
            m = model_of(c)
            rows.append(
                {
                    "dataset": ds,
                    "scenario": sc,
                    "repeat": rep,
                    "cfg": c,
                    "fit_s": r["time"].get(f"{m}_fit", np.nan),
                    "explain_s": r["time"].get(f"{c}_explain", np.nan),
                }
            )
    return pd.DataFrame(rows)


def kendall_runs(R: Results) -> pd.DataFrame:
    """Kendall's W across repeats within (dataset, scenario, configuration)."""
    groups: dict[tuple[str, str, str], list[list[float]]] = {}
    for (ds, sc, _), r in sorted(R.items()):
        for c, g in r["glob"].items():
            if "#" not in c:
                groups.setdefault((ds, sc, c), []).append(g)
    return pd.DataFrame(
        [
            {"dataset": ds, "scenario": sc, "cfg": c, "kendall_w": M.kendall_w(np.asarray(v))}
            for (ds, sc, c), v in groups.items()
            if len(v) >= 2
        ],
        columns=["dataset", "scenario", "cfg", "kendall_w"],  # one repeat: no W, but a well-formed table
    )


# ---------------------------------------------------------------- blocks & helpers
def blocks(df: pd.DataFrame, value: str, key: str = "cfg", scenarios: list[str] | None = None) -> pd.DataFrame:
    """Friedman blocks: dataset × scenario, value averaged over repeats (master prompt §2.6)."""
    d = df if scenarios is None else df[df.scenario.isin(scenarios)]
    return d.groupby(["dataset", "scenario", key])[value].mean().unstack(key)


def ordered(cols: list[str], order: tuple[str, ...] = CONFIGS) -> list[str]:
    return [c for c in order if c in cols] + sorted(c for c in cols if c not in order)


def _verdict(n_ok: int, n_all: int) -> str:
    if n_all == 0:
        return "not evaluable"
    return "supported" if n_ok == n_all else ("partly supported" if n_ok > 0 else "not supported")
