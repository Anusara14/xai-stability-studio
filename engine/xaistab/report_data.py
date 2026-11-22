"""Aggregate tables, summary.json (RQ answers, H1–H3 verdicts, tests) and UI JSON.
Every number the UI, README and report show comes from here (master prompt §0 rule)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import analysis as A
from . import hypotheses as H
from . import metrics as M
from .config import BUILT_IN, CONFIG_MODEL, CONFIGS, MODELS, StudyConfig
from .stats import bootstrap_ci, friedman, holm, pairwise_wilcoxon, wilcoxon_test

LOW = A.H2_LOW
HIGH = A.H2_HIGH
TRADEOFF_RULE = (
    "Within a scenario, a configuration is Pareto-optimal if no other configuration has "
    "both higher mean F1 and higher mean Spearman ρ. The single best trade-off is the "
    "highest mean of min–max-normalised F1 and ρ."
)


def family(c: str) -> str:
    return "Built-in" if c in BUILT_IN else ("Permutation" if c.startswith("PI-") else "Post-hoc")


def _ci(x: pd.Series) -> tuple[float, float]:
    return bootstrap_ci(x.to_numpy())


# ---------------------------------------------------------------- tables
def overall(S: pd.DataFrame) -> pd.DataFrame:
    blk = A.blocks(S, "spearman")
    rows = []
    for c in A.ordered(list(S.cfg.unique()), CONFIGS):
        d = S[S.cfg == c]
        lo, hi = _ci(blk[c]) if c in blk else (np.nan, np.nan)
        rows.append(
            {
                "cfg": c,
                "family": family(c),
                "spearman": d.spearman.mean(),
                "spearman_sd": d.spearman.std(),
                "spearman_ci_lo": lo,
                "spearman_ci_hi": hi,
                "jaccard5": d.jaccard5.mean(),
                "cosine": d.cosine.mean(),
                "local_jaccard3": d.get("local_jaccard3", pd.Series(dtype=float)).mean(),
                "decoupling": d.get("decoupling", pd.Series(dtype=float)).mean(),
                "n_runs": len(d),
            }
        )
    return pd.DataFrame(rows)


def by_scenario(df: pd.DataFrame, value: str, key: str, order: tuple[str, ...], scen: list[str]) -> pd.DataFrame:
    t = df.pivot_table(index=key, columns="scenario", values=value, aggfunc="mean")
    return t.reindex(index=A.ordered(list(t.index), order), columns=[s for s in scen if s in t.columns])


def audc_table(S: pd.DataFrame, P: pd.DataFrame, cfg: StudyConfig) -> pd.DataFrame:
    fams = {
        "missing": [s for s in cfg.scenarios if s.family == "missing"],
        "noise": [s for s in cfg.scenarios if s.family == "noise"],
    }
    f0 = P[P.scenario == A.BASE].groupby("model").f1.mean()
    rows = []
    for c in A.ordered(list(S.cfg.unique()), CONFIGS):
        row: dict[str, Any] = {"cfg": c}
        for fam, sc in fams.items():
            present = [s for s in sc if s.name in set(S.scenario)]
            if not present:
                continue
            levels = [s.level for s in present]
            row[f"audc_{fam}"] = M.audc(
                levels, [S[(S.cfg == c) & (S.scenario == s.name)].spearman.mean() for s in present]
            )
            m = A.model_of(c)
            rel = [P[(P.model == m) & (P.scenario == s.name)].f1.mean() / f0[m] for s in present]
            row[f"audc_f1_{fam}"] = M.audc(levels, rel)
        rows.append(row)
    return pd.DataFrame(rows)


def frontier(S: pd.DataFrame, P: pd.DataFrame) -> pd.DataFrame:
    rows = []
    main = S[S.cfg.isin(CONFIGS)]
    for sc, d in main.groupby("scenario"):
        pts = []
        for c, g in d.groupby("cfg"):
            f1 = P[(P.scenario == sc) & (P.model == CONFIG_MODEL[c])].f1.mean()
            pts.append({"scenario": sc, "cfg": c, "f1": f1, "spearman": g.spearman.mean()})
        f = pd.DataFrame(pts)
        f["pareto"] = [
            not ((f.f1 >= r.f1) & (f.spearman >= r.spearman) & ((f.f1 > r.f1) | (f.spearman > r.spearman))).any()
            for r in f.itertuples()
        ]
        norm = lambda s: (s - s.min()) / (s.max() - s.min()) if s.max() > s.min() else s * 0 + 1  # noqa: E731
        f["tradeoff_score"] = (norm(f.f1) + norm(f.spearman)) / 2
        rows.append(f)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def degradation_type(S: pd.DataFrame) -> pd.DataFrame:
    """C5: missingness vs noise vs combined at matched levels (10% and 20%)."""
    match = {10: ("S2_miss10", "S6_noise10", "S8_comb10"), 20: ("S3_miss20", "S7_noise20", "S9_comb20")}
    rows = []
    for lvl, (m, n, cmb) in match.items():
        for c in A.ordered(list(S.cfg.unique()), CONFIGS):
            g = S[S.cfg == c].groupby("scenario").spearman.mean()
            if all(s in g for s in (m, n, cmb)):
                rows.append({"level": lvl, "cfg": c, "missing": g[m], "noise": g[n], "combined": g[cmb]})
    return pd.DataFrame(rows)


def sensitivity(S: pd.DataFrame) -> pd.DataFrame:
    """C6: MCAR vs MAR (S3 vs S10) and median vs KNN (S3 vs S11), paired by dataset × repeat."""
    rows = []
    for label, other in (("MAR vs MCAR", "S10_MAR20"), ("KNN vs median", "S11_miss20_KNN")):
        for c in A.ordered(list(S.cfg.unique()), CONFIGS):
            a = S[(S.cfg == c) & (S.scenario == other)].set_index(["dataset", "repeat"]).spearman
            b = S[(S.cfg == c) & (S.scenario == "S3_miss20")].set_index(["dataset", "repeat"]).spearman
            j = pd.concat([a, b], axis=1, keys=["x", "y"]).dropna()
            t = wilcoxon_test(j.x.to_numpy(), j.y.to_numpy()) if len(j) else None
            if t:
                rows.append({"comparison": label, "cfg": c, **t})
    df = pd.DataFrame(rows)
    if not df.empty:
        df["p_holm"] = df.groupby("comparison").p.transform(lambda p: pd.Series(holm(p.tolist()), index=p.index))
    return df


def build_tables(R: A.Results, cfg: StudyConfig) -> dict[str, pd.DataFrame]:
    S, P = A.stability_runs(R), A.performance_runs(R)
    if S.empty:
        raise ValueError("analysis needs the S0 baseline plus at least one degraded scenario")
    F, C, K = A.floor_runs(R), A.cost_runs(R), A.kendall_runs(R)
    scen = [s.name for s in cfg.scenarios]
    deg = scen[1:]
    blk = A.blocks(S[S.cfg.isin(CONFIGS)], "spearman")
    T: dict[str, pd.DataFrame] = {
        "stability_all_runs": S,
        "performance_all_runs": P,
        "floors_all_runs": F,
        "cost_all_runs": C,
        "kendall_w_all": K,
        "T1_overall_stability": overall(S[S.cfg.isin(CONFIGS)]),
        "T2_spearman_by_scenario": by_scenario(S, "spearman", "cfg", CONFIGS, deg),
        "T3_f1_by_scenario": by_scenario(P, "f1", "model", MODELS, scen),
        "T4_kendall_w": by_scenario(K, "kendall_w", "cfg", CONFIGS, scen),
        "T5_audc": audc_table(S[S.cfg.isin(CONFIGS)], P, cfg),
        "T6_wilcoxon_holm": pairwise_wilcoxon(blk, A.PLANNED_PAIRS),
        "T8_loss_vs_f1": H.loss_blocks(S[S.cfg.isin(CONFIGS)], P)
        .groupby(["cfg", "scenario"])[["stab_loss", "f1_loss"]]
        .mean()
        .reset_index(),
        "T11_permutation_stability": overall(S[S.cfg.str.startswith("PI-")]),
        "T12_frontier": frontier(S, P),
        "T13_cost": C.groupby("cfg")[["fit_s", "explain_s"]]
        .mean()
        .reindex(A.ordered(list(C.cfg.unique()), CONFIGS))
        .reset_index(),
        "T14_local_jaccard": by_scenario(S.dropna(subset=["local_jaccard3"]), "local_jaccard3", "cfg", CONFIGS, deg),
        "T15_degradation_type": degradation_type(S[S.cfg.isin(CONFIGS)]),
        "T16_sensitivity": sensitivity(S[S.cfg.isin(CONFIGS)]),
    }
    T["T2b_spearman_by_dataset"] = S.pivot_table(
        index=["dataset", "cfg"], columns="scenario", values="spearman", aggfunc="mean"
    ).reindex(columns=deg)
    T["T3b_f1_by_dataset"] = P.pivot_table(
        index=["dataset", "model"], columns="scenario", values="f1", aggfunc="mean"
    ).reindex(columns=scen)
    T["T3c_performance_metrics"] = (
        P.groupby(["model", "scenario"])[["acc", "prec", "rec", "f1", "bacc", "auc", "f1_drop_pct"]]
        .mean()
        .reset_index()
    )
    dc = S.dropna(subset=["decoupling"])
    T["T9_decoupling_sensitivity"] = (
        dc.groupby("cfg")[list(A.DECOUPLING_VARIANTS)]
        .mean()
        .reindex(A.ordered(list(dc.cfg.unique()), CONFIGS))
        .reset_index()
    )
    if not F.empty:
        T["T10_floors"] = (
            F.groupby(["cfg", "kind"])[["spearman", "jaccard5", "cosine", "local_jaccard3"]].mean().reset_index()
        )
    return T


# ---------------------------------------------------------------- summary.json
def _f(x: Any, nd: int = 4) -> Any:
    """JSON-safe rounding; NaN/inf become None."""
    if isinstance(x, (float, np.floating)):
        # significant figures, not decimals: tiny p-values must not round to 0
        return None if not math.isfinite(float(x)) else float(f"{float(x):.{nd}g}")
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, dict):
        return {str(k): _f(v, nd) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_f(v, nd) for v in x]
    return x


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return _f(
        df.reset_index().to_dict(orient="records")
        if df.index.name or isinstance(df.index, pd.MultiIndex)
        else df.to_dict(orient="records")
    )


def _differ(what: str, metric: str, fr: dict[str, Any]) -> str:
    verb = "differed significantly" if fr["p"] < 0.05 else "did not differ significantly"
    return f"{what} {verb} in {metric} (Friedman χ² = {fr['chi2']:.1f}, p = {fr['p']:.2g}, {fr['n_blocks']} blocks)."


def rq1(P: pd.DataFrame) -> dict[str, Any]:
    deg = P[P.scenario != A.BASE]
    drops = deg.groupby(["model", "scenario"]).f1_drop_pct.mean()
    worst = drops.idxmax()
    base = P[P.scenario == A.BASE].groupby("model").f1.mean()
    fr = friedman(A.blocks(deg, "f1", key="model"))
    per_model = {
        m: {"f1_baseline": base.get(m), "max_mean_f1_drop_pct": drops[m].max(), "worst_scenario": drops[m].idxmax()}
        for m in drops.index.get_level_values(0).unique()
    }
    text = (
        f"The largest mean relative F1 drop was {drops.max():.1f}% ({worst[0]} under {worst[1]}); "
        f"the mean drop across all models and degraded scenarios was {drops.mean():.1f}%."
    )
    if fr:
        text += f" {_differ('Models', 'F1', fr)}"
    return {
        "answer": text,
        "max_mean_f1_drop_pct": drops.max(),
        "worst": list(worst),
        "per_model": per_model,
        "friedman_f1": fr,
    }


def rq2(S: pd.DataFrame, T1: pd.DataFrame, W: pd.DataFrame) -> dict[str, Any]:
    fr = friedman(A.blocks(S, "spearman"))
    best, worst = T1.loc[T1.spearman.idxmax()], T1.loc[T1.spearman.idxmin()]
    fam = T1.groupby("family").spearman.mean()
    text = (
        f"Mean global stability (Spearman ρ vs clean baseline) was highest for {best.cfg} "
        f"({best.spearman:.3f}) and lowest for {worst.cfg} ({worst.spearman:.3f})."
    )
    # a custom run may hold only one family: name only the averages that exist
    if "Built-in" in fam and "Post-hoc" in fam:
        text += f" Built-in configurations averaged {fam['Built-in']:.3f}; post-hoc averaged {fam['Post-hoc']:.3f}."
    elif len(fam):
        text += f" {fam.index[0]} configurations averaged {fam.iloc[0]:.3f}."
    if fr:
        text += f" {_differ('Configurations', 'stability', fr)}"
    return {
        "answer": text,
        "ranking": _records(
            T1[["cfg", "family", "spearman", "spearman_ci_lo", "spearman_ci_hi"]].sort_values(
                "spearman", ascending=False
            )
        ),
        "family_means": fam.to_dict(),
        "friedman_stability": fr,
        "planned_pairs": _records(W),
    }


def rq3(h3: dict[str, Any], T9: pd.DataFrame) -> dict[str, Any]:
    t = pd.DataFrame(h3["tests"])
    faster = int(t.passes.sum()) if not t.empty else 0
    ratio = (t.mean_stability_loss / t.mean_f1_loss.where(t.mean_f1_loss > 0)).median() if not t.empty else float("nan")
    text = (
        f"Explanation stability fell faster than F1 for {faster} of {len(t)} configurations (one-sided Wilcoxon, Holm)."
    )
    if np.isfinite(ratio):  # undefined when F1 never fell (e.g. a tiny custom run)
        text += f" Median ratio of stability loss to F1 loss: {ratio:.1f}×."
    if not T9.empty:  # only configurations with local explanations have a decoupling rate
        text += (
            f" Mean decoupling (same prediction, changed explanation) ranged from "
            f"{T9.decoupling.min():.1f}% to {T9.decoupling.max():.1f}% of test instances."
        )
    return {
        "answer": text,
        "n_faster": faster,
        "n_configs": len(t),
        "median_loss_ratio": ratio,
        "decoupling": _records(T9),
        "h3_verdict": h3["verdict"],
    }


def _order_flips(means_lo: pd.Series, means_hi: pd.Series) -> list[list[str]]:
    flips = []
    cs = [c for c in means_lo.index if c in means_hi.index]
    for i, a in enumerate(cs):
        for b in cs[i + 1 :]:
            if np.sign(means_lo[a] - means_lo[b]) * np.sign(means_hi[a] - means_hi[b]) < 0:
                flips.append([a, b])
    return flips


def rq4(Fr: pd.DataFrame, S: pd.DataFrame) -> dict[str, Any]:
    best = Fr.loc[Fr.groupby("scenario").tradeoff_score.idxmax()][["scenario", "cfg", "f1", "spearman"]]
    pareto = Fr[Fr.pareto].groupby("scenario").cfg.apply(list).to_dict()
    main = S[S.cfg.isin(CONFIGS)]
    lo = main[main.scenario.isin(LOW)].groupby("cfg").spearman.mean()
    hi = main[main.scenario.isin(HIGH)].groupby("cfg").spearman.mean()
    flips = _order_flips(lo, hi)
    counts = best.cfg.value_counts()
    text = (
        f"{counts.index[0]} gave the best accuracy–stability trade-off in {counts.iloc[0]} of {len(best)} "
        f"degraded scenarios. {len(flips)} pair(s) of configurations swapped their stability order "
        f"between low and high degradation."
    )
    return {
        "answer": text,
        "rule": TRADEOFF_RULE,
        "best_per_scenario": _records(best),
        "pareto": pareto,
        "stability_order_flips": flips,
        "low_scenarios": LOW,
        "high_scenarios": HIGH,
    }


def build_summary(
    T: dict[str, pd.DataFrame], cfg: StudyConfig, R: A.Results, tuned: dict[str, Any] | None
) -> dict[str, Any]:
    S = T["stability_all_runs"]
    P = T["performance_all_runs"]
    main = S[S.cfg.isin(CONFIGS)]
    hyp = [H.h1(main), H.h2(main), H.h3(main, P)] if len(main) else []
    jobs = pd.DataFrame(
        [
            {
                "dataset": k[0],
                "scenario": k[1],
                "rows": r["n_train"] + r["n_test"],
                "missing_rate": r["missing_rate"],
                "mar_driver": r["mar_driver"],
            }
            for k, r in R.items()
        ]
    )
    floors = T.get("T10_floors", pd.DataFrame())
    meta = {
        "n_jobs": len(R),
        "datasets": jobs.groupby("dataset").rows.first().to_dict(),
        "repeats": cfg.repeats,
        "scenarios": [s.name for s in cfg.scenarios],
        "configs": [c for c in CONFIGS if c in set(S.cfg)],
        "n_local": cfg.n_local,
        "lime_samples": cfg.lime_samples,
        "lime_floor_runs": cfg.lime_floor_runs,
        "decoupling_threshold": cfg.decoupling_threshold,
        "tuned_params": tuned or {},
        "mar_drivers": jobs.dropna(subset=["mar_driver"]).groupby("dataset").mar_driver.unique().map(sorted).to_dict(),
        "missing_rate_by_scenario": jobs.groupby("scenario").missing_rate.mean().to_dict(),
    }
    out = {
        "meta": meta,
        "rq1": rq1(P),
        "rq2": rq2(main, T["T1_overall_stability"], T["T6_wilcoxon_holm"]),
        "hypotheses": hyp,
        "floors": _records(floors),
        "audc": _records(T["T5_audc"]),
    }
    if hyp:
        out["rq3"] = rq3(hyp[2], T["T9_decoupling_sensitivity"])
    out["rq4"] = rq4(T["T12_frontier"], S)
    return _f(out)


# ---------------------------------------------------------------- writers
def write_outputs(T: dict[str, pd.DataFrame], summary: dict[str, Any], results_dir: str | Path) -> Path:
    out = Path(results_dir)
    (out / "tables").mkdir(parents=True, exist_ok=True)
    for name, df in T.items():
        keep_index = df.index.name is not None or isinstance(df.index, pd.MultiIndex)
        df.round(6).to_csv(out / "tables" / f"{name}.csv", index=keep_index)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


# ---------------------------------------------------------------- UI JSON (rendered by the frontend)
def _series(
    df: pd.DataFrame,
    key: str,
    items: list[str],
    scen: list[tuple[str, float]],
    value: str,
    start: dict[str, float] | None,
) -> list[dict[str, Any]]:
    out = []
    for it in items:
        pts = (
            [{"level": 0.0, "scenario": A.BASE, "mean": start[it], "ci_lo": start[it], "ci_hi": start[it]}]
            if start
            else []
        )
        for name, lvl in scen:
            v = df[(df[key] == it) & (df.scenario == name)][value].dropna()
            if len(v):
                lo, hi = bootstrap_ci(v.to_numpy())
                pts.append({"level": lvl, "scenario": name, "mean": float(v.mean()), "ci_lo": lo, "ci_hi": hi})
        out.append({"id": it, "points": pts})
    return out


def ui_payload(T: dict[str, pd.DataFrame], summary: dict[str, Any], cfg: StudyConfig) -> dict[str, Any]:
    S, P = T["stability_all_runs"], T["performance_all_runs"]
    main = S[S.cfg.isin(CONFIGS)]
    cfgs = [c for c in CONFIGS if c in set(main.cfg)]
    mdl = [m for m in MODELS if m in set(P.model)]
    fam = {f: [(s.name, s.level) for s in cfg.scenarios if s.family == f] for f in ("missing", "noise", "combined")}
    T2 = T["T2_spearman_by_scenario"]
    return _f(
        {
            "configs": [{"id": c, "family": family(c), "model": CONFIG_MODEL[c]} for c in cfgs],
            "stability_curves": {
                f: _series(main, "cfg", cfgs, sc, "spearman", dict.fromkeys(cfgs, 1.0)) for f, sc in fam.items()
            },
            # F1 as % of the same repeat's clean F1 (absolute F1 per dataset is in T3b)
            "performance_curves": {
                f: _series(P.assign(f1_rel=100 - P.f1_drop_pct), "model", mdl, sc, "f1_rel", dict.fromkeys(mdl, 100.0))
                for f, sc in fam.items()
            },
            "frontier": _records(T["T12_frontier"]),
            "heatmap": {"rows": list(T2.index), "cols": list(T2.columns), "values": T2.to_numpy(dtype=float).tolist()},
            "kendall_w": _records(T["T4_kendall_w"]),
            "decoupling": _records(T["T9_decoupling_sensitivity"]),
            "floors": summary.get("floors", []),
            "overall": _records(T["T1_overall_stability"]),
            "audc": summary.get("audc", []),
            "local_jaccard": _records(T["T14_local_jaccard"]),
            "cost": _records(T["T13_cost"]),
        }
    )


def explanations_payload(R: A.Results, max_local: int = 20) -> dict[str, Any]:
    """Explanation Comparison data (proposal §17.2): per dataset, the mean global importance of
    every configuration in every scenario, and repeat 0's local explanations and predictions for
    the first `max_local` fixed test instances (same instances in every scenario)."""
    out: dict[str, Any] = {}
    for ds in sorted({k[0] for k in R}):
        runs = {k: r for k, r in R.items() if k[0] == ds}
        first = next(iter(runs.values()))
        glob: dict[str, dict[str, list[float]]] = {}
        for (_, sc, _), r in sorted(runs.items()):
            for c, v in r["glob"].items():
                if "#" not in c:
                    glob.setdefault(c, {}).setdefault(sc, []).append(v)
        rep0 = {sc: r for (_, sc, rep), r in runs.items() if rep == 0}
        out[ds] = {
            "features": first["features"],
            "global": {c: {sc: np.mean(v, axis=0).tolist() for sc, v in d.items()} for c, d in glob.items()},
            "local": {
                "instances": first["local_idx"][:max_local],
                "pred": {sc: {m: p[:max_local] for m, p in r["pred_local"].items()} for sc, r in rep0.items()},
                "explanations": {
                    sc: {c: v[:max_local] for c, v in r["loc"].items() if "#" not in c} for sc, r in rep0.items()
                },
            },
        }
    return _f(out, 3)


def analyze(
    R: A.Results, cfg: StudyConfig, tuned: dict[str, Any] | None = None, figures: bool = True
) -> dict[str, Any]:
    """Full analysis: tables -> summary.json -> ui/findings.json -> figures."""
    T = build_tables(R, cfg)
    summary = build_summary(T, cfg, R, tuned)
    out = write_outputs(T, summary, cfg.results_dir)
    (out / "ui").mkdir(exist_ok=True)
    (out / "ui" / "findings.json").write_text(
        json.dumps(ui_payload(T, summary, cfg), ensure_ascii=False), encoding="utf-8"
    )
    (out / "ui" / "explanations.json").write_text(json.dumps(explanations_payload(R)), encoding="utf-8")
    if figures:
        from .figures import all_figures

        all_figures(T, summary, cfg, out / "figures")
    return summary
