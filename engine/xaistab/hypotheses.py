"""H1–H3 verdicts computed from data, using the rules fixed in PLAN §3 BEFORE the tuned run.

Inputs are run-level stability (S) and performance (P) frames from analysis.py.
Each verdict carries the rule text, the tests and the numbers that produced it."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .analysis import ALPHA, BASE, H2_HIGH, H2_LOW, H2_MARGIN, _verdict, blocks, model_of
from .stats import holm, wilcoxon_test

H1_RULE = (
    "For each of EBM and LR-coef against each of RF-LIME and XGB-LIME: two-sided Wilcoxon "
    "signed-rank over dataset×scenario blocks (Holm across the 4 pairs). A pair passes when "
    "the built-in side has the higher mean, Holm p < 0.05, and the higher mean at every one "
    "of the degraded scenarios. Supported = all 4 pass; partly = 1–3; not supported = 0."
)
H2_RULE = (
    "For RF-SHAP and XGB-SHAP against EBM. Low = S1,S2,S5,S6; high = S3,S4,S7,S9. Comparable "
    f"at low = |mean Δρ| < {H2_MARGIN} and Wilcoxon not significant on low blocks. Diverges "
    "at high = |mean Δρ| at high > at low and Wilcoxon significant on high blocks. Holm across "
    "the 4 tests. Supported = both configurations meet both conditions; partly = one "
    "configuration meets both conditions, or one condition holds for both configurations; "
    "not supported = otherwise."
)
H3_RULE = (
    "Per configuration, per block: stability loss = (1 − ρ)·100, performance loss = relative "
    "F1 drop %. One-sided Wilcoxon (stability loss > F1 loss), Holm across configurations. "
    "Supported = all configurations significant; partly = at least one; not supported = none."
)


def h1(S: pd.DataFrame) -> dict[str, Any]:
    blk = blocks(S, "spearman")
    level = S.groupby(["scenario", "cfg"]).spearman.mean().unstack("cfg")
    pairs = [(a, b) for a in ("EBM", "LR-coef") for b in ("RF-LIME", "XGB-LIME") if a in blk and b in blk]
    tests = [wilcoxon_test(blk[a].to_numpy(), blk[b].to_numpy()) for a, b in pairs]
    ph = holm([t["p"] if t else 1.0 for t in tests])
    rows: list[dict[str, Any]] = []
    for (a, b), t, p in zip(pairs, tests, ph, strict=True):
        every = bool((level[a] > level[b]).all())
        ok = bool(t and t["mean_diff"] > 0 and p < ALPHA and every)
        rows.append(
            {
                "built_in": a,
                "lime": b,
                "p_holm": p,
                "higher_at_every_level": every,
                "levels_higher": int((level[a] > level[b]).sum()),
                "n_levels": int(len(level)),
                "passes": ok,
                **(t or {}),
            }
        )
    n_ok = sum(bool(r["passes"]) for r in rows)
    verdict = "not evaluable" if len(rows) < 4 else _verdict(n_ok, len(rows))  # the rule needs all 4 pairs
    return {"id": "H1", "verdict": verdict, "rule": H1_RULE, "tests": rows}


def _h2_side(S: pd.DataFrame, cfg: str, scen: list[str]) -> dict[str, Any] | None:
    blk = blocks(S, "spearman", scenarios=scen)
    if cfg not in blk or "EBM" not in blk or blk.empty:
        return None
    t = wilcoxon_test(blk[cfg].to_numpy(), blk["EBM"].to_numpy())
    diff = float((blk[cfg] - blk["EBM"]).mean())
    return {"abs_mean_diff": abs(diff), "mean_diff": diff, "p": t["p"] if t else 1.0, "test": t}


def h2(S: pd.DataFrame) -> dict[str, Any]:
    sides = {
        (c, side): _h2_side(S, c, scen)
        for c in ("RF-SHAP", "XGB-SHAP")
        for side, scen in (("low", H2_LOW), ("high", H2_HIGH))
    }
    keys = [k for k, v in sides.items() if v is not None]
    for k, ph in zip(keys, holm([sides[k]["p"] for k in keys]), strict=True):  # type: ignore[index]
        sides[k]["p_holm"] = ph  # type: ignore[index]
    rows: list[dict[str, Any]] = []
    for c in ("RF-SHAP", "XGB-SHAP"):
        lo, hi = sides[(c, "low")], sides[(c, "high")]
        if lo is None or hi is None:
            continue
        comparable = lo["abs_mean_diff"] < H2_MARGIN and lo["p_holm"] >= ALPHA
        diverges = hi["abs_mean_diff"] > lo["abs_mean_diff"] and hi["p_holm"] < ALPHA
        rows.append({"cfg": c, "low": lo, "high": hi, "comparable_low": comparable, "diverges_high": diverges})
    if len(rows) < 2:  # the rule needs both SHAP configurations
        return {"id": "H2", "verdict": "not evaluable", "rule": H2_RULE, "tests": rows}
    per_cfg = [r["comparable_low"] and r["diverges_high"] for r in rows]
    per_cond = [all(r["comparable_low"] for r in rows), all(r["diverges_high"] for r in rows)]
    verdict = (
        "supported" if all(per_cfg) else ("partly supported" if any(per_cfg) or any(per_cond) else "not supported")
    )
    return {"id": "H2", "verdict": verdict, "rule": H2_RULE, "tests": rows}


def loss_blocks(S: pd.DataFrame, P: pd.DataFrame) -> pd.DataFrame:
    """Per (dataset, scenario, cfg): mean stability loss and mean F1 loss of its model."""
    st = S[~S.cfg.str.startswith("PI-")]  # the permutation cross-check is not a configuration
    sl = st.assign(stab_loss=(1 - st.spearman) * 100).groupby(["dataset", "scenario", "cfg"]).stab_loss.mean()
    pl = P[P.scenario != BASE].groupby(["dataset", "scenario", "model"]).f1_drop_pct.mean()
    df = sl.reset_index()
    df["f1_loss"] = [
        pl.get((d, s, model_of(c)), np.nan) for d, s, c in zip(df.dataset, df.scenario, df.cfg, strict=True)
    ]
    return df


def h3(S: pd.DataFrame, P: pd.DataFrame) -> dict[str, Any]:
    L = loss_blocks(S, P)
    cfgs = list(L.cfg.unique())
    tests = {
        c: wilcoxon_test(L[L.cfg == c].stab_loss.to_numpy(), L[L.cfg == c].f1_loss.to_numpy(), "greater") for c in cfgs
    }
    keys = [c for c in cfgs if tests[c] is not None]
    ph = dict(zip(keys, holm([tests[c]["p"] for c in keys]), strict=True))  # type: ignore[index]
    rows = [
        {
            "cfg": c,
            "mean_stability_loss": float(L[L.cfg == c].stab_loss.mean()),
            "mean_f1_loss": float(L[L.cfg == c].f1_loss.mean()),
            "p_holm": ph.get(c, 1.0),
            "passes": bool(c in ph and ph[c] < ALPHA),
            **(tests[c] or {}),
        }
        for c in cfgs
    ]
    return {"id": "H3", "verdict": _verdict(sum(r["passes"] for r in rows), len(rows)), "rule": H3_RULE, "tests": rows}
