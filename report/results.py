"""Chapters 5–9 of the final report: results, discussion, testing, limitations, conclusion.

Every number is read from study/results or report/evidence. Sentences whose wording depends on the data
are guarded with `check`, so a changed result stops the build instead of producing a false sentence.
"""

from __future__ import annotations

import pandas as pd
from kit import ROOT, Data, Report, check, f1, f2, f3, join, pct, pnum, pval, sci, words
from xaistab.config import CONFIG_MODEL, CONFIGS, DEFAULT_SCENARIOS, LIME_CONFIGS, MODELS

FIGS = ROOT / "study" / "results" / "figures"
SCEN = [s.name for s in DEFAULT_SCENARIOS]
DEGRADED = SCEN[1:]
MODEL_LABEL = {
    "LR": "Logistic Regression",
    "DT": "Decision Tree",
    "EBM": "EBM",
    "RF": "Random Forest",
    "XGB": "XGBoost",
}


def sid(name: str) -> str:
    return name.split("_")[0]


def _diff(a: float, b: float) -> str:
    d = abs(a - b)
    return "less than 0.001" if d < 0.0005 else f3(d)


def friedman_text(fr: dict) -> str:
    p = fr["p"]
    ptxt = f"p = {sci(p)}" if p < 0.001 else pval(p)
    return f"χ²({fr['k'] - 1}, N = {fr['n_blocks']}) = {f1(fr['chi2'])}, {ptxt}"


# ---------------------------------------------------------------- chapter 5


def chapter5(r: Report, D: Data) -> None:
    S = D.S
    r.h(1, "5 Results")
    r.p(
        f"All {S['meta']['n_jobs']} runs finished. Each result below is a mean over the three datasets and "
        f"{S['meta']['repeats']} repeats unless stated otherwise. Statistical tests use the {len(D.S['meta']['datasets'])} "
        f"datasets × {len(DEGRADED)} degraded scenarios as blocks.",
        align="justify",
    )
    rq1(r, D)
    rq2(r, D)
    rq3(r, D)
    rq4(r, D)
    sensitivity(r, D)
    hypotheses(r, D)
    if D.ext:
        extension(r, D)


def rq1(r: Report, D: Data) -> None:
    S = D.S["rq1"]
    fr = S["friedman_f1"]
    pm = S["per_model"]
    r.h(2, "5.1 RQ1: Predictive performance under degradation")
    t3c = D.t("T3c").query("scenario == 'S0_baseline'").set_index("model")
    rows = [
        (
            m,
            f3(t3c.loc[m, "f1"]),
            f3(t3c.loc[m, "bacc"]),
            f3(t3c.loc[m, "auc"]),
            pct(pm[m]["max_mean_f1_drop_pct"]),
            sid(pm[m]["worst_scenario"]),
        )
        for m in pm
    ]
    best = max(pm, key=lambda m: pm[m]["f1_baseline"])
    worst_drop = max(pm, key=lambda m: pm[m]["max_mean_f1_drop_pct"])
    ranks = fr["mean_ranks"]
    order = sorted(ranks, key=ranks.get)
    r.p(
        f"Performance changed little. At baseline, mean F1 ranged from {f3(min(v['f1_baseline'] for v in pm.values()))} "
        f"to {f3(pm[best]['f1_baseline'])} ({best}), and the largest mean relative F1 drop in any scenario was "
        f"{pct(S['max_mean_f1_drop_pct'])} ({worst_drop} under {sid(S['worst'][1])}, "
        f"{_label(S['worst'][1])}). Table {r.ref('tab:f1')} gives the baseline values and the worst drop for each "
        f"model, and Figure {r.ref('fig:perf')} shows F1 relative to each repeat's clean baseline as damage grows.",
        align="justify",
    )
    r.table(
        "tab:f1",
        "Baseline performance and worst relative F1 drop by model",
        ["Model", "F1 (S0)", "Balanced acc. (S0)", "ROC-AUC (S0)", "Worst mean F1 drop", "Scenario"],
        rows,
        widths=[0.9, 0.9, 1.3, 1.1, 1.4, 1.0],
        note="Means over three datasets and all repeats. The full per-scenario "
        "and per-dataset values are in tables T3 and T3b of the study output.",
    )
    r.figure(
        "fig:perf", FIGS / "fig_performance_curves.png", "F1 as a percentage of the clean baseline by type of damage"
    )
    r.p(
        f"The models still differed significantly in F1 across blocks (Friedman {friedman_text(fr)}). Mean ranks were "
        + join([f"{m} {f2(ranks[m])}" for m in order])
        + f" (lower is better; Nemenyi critical difference "
        f"{f2(fr['critical_difference'])}). ",
        _nemenyi_sentence(fr, "DT"),
        align="justify",
    )
    t3b = D.t("T3b")
    wine = t3b[t3b.dataset == "wine_quality"]
    r.p(
        "Absolute F1 depends strongly on the dataset: the red Wine Quality task is imbalanced and hard, with clean F1 "
        f"between {f3(wine.S0_baseline.min())} and {f3(wine.S0_baseline.max())}, while Breast Cancer is easy. This is "
        "why performance curves are shown relative to each repeat's own baseline.",
        align="justify",
    )


def _nemenyi_sentence(fr: dict, model: str) -> str:
    p = fr["nemenyi_p"][model]
    others = [m for m in p if m != model]
    sig = [m for m in others if p[m] < 0.05]
    check(len(sig) == len(others), f"{model} differs from all others in Nemenyi")
    rest = [m for m in others]
    nonsig = all(fr["nemenyi_p"][a][b] >= 0.05 for a in rest for b in rest if a != b)
    check(nonsig, "the remaining models do not differ in Nemenyi")
    return (
        f"The Decision Tree was significantly worse than every other model, while {join(sorted(rest))} did not "
        "differ significantly from one another."
    )


def _label(name: str) -> str:
    s = next(x for x in DEFAULT_SCENARIOS if x.name == name)
    parts = []
    if s.missing:
        parts.append(f"{round(s.missing * 100)}% missing")
    if s.noise:
        parts.append(f"{round(s.noise * 100)}% noise")
    out = " and ".join(parts) or "clean baseline"
    if s.mechanism == "MAR":
        out += " (MAR)"
    if s.imputer == "knn":
        out += " with KNN imputation"
    return out


def rq2(r: Report, D: Data) -> None:
    S = D.S["rq2"]
    fr = S["friedman_stability"]
    t1 = D.t("T1").set_index("cfg")
    rk = S["ranking"]
    r.h(2, "5.2 RQ2: Stability of built-in and post-hoc explanations")
    rows = []
    for c in CONFIGS:
        x = t1.loc[c]
        rows.append(
            (
                c,
                x.family,
                f"{f3(x.spearman)} [{f3(x.spearman_ci_lo)}, {f3(x.spearman_ci_hi)}]",
                f3(x.jaccard5),
                f3(x.cosine),
                "–" if pd.isna(x.local_jaccard3) else f3(x.local_jaccard3),
            )
        )
    fam = S["family_means"]
    r.p(
        f"Table {r.ref('tab:stab')} summarises global and local stability over all degraded runs. {rk[0]['cfg']} was "
        f"the most stable configuration (mean ρ = {f3(rk[0]['spearman'])}), followed by {rk[1]['cfg']} "
        f"({f3(rk[1]['spearman'])}); {rk[-1]['cfg']} was by far the least stable ({f3(rk[-1]['spearman'])}). On "
        f"average, built-in configurations reached ρ = {f3(fam['Built-in'])} and post-hoc configurations "
        f"{f3(fam['Post-hoc'])}, but this family average hides large differences within each family: the two "
        "Random Forest configurations lead, the two XGBoost configurations trail all but the Decision Tree, and "
        "Logistic Regression and EBM sit between them.",
        align="justify",
    )
    check(rk[0]["cfg"].startswith("RF") and rk[1]["cfg"].startswith("RF"), "two RF configurations lead")
    check(rk[-1]["cfg"] == "DT-imp", "DT-imp is last")
    check({x["cfg"] for x in rk[-3:-1]} == {"XGB-SHAP", "XGB-LIME"}, "XGB configurations just above DT")
    r.table(
        "tab:stab",
        "Explanation stability by configuration (all degraded scenarios)",
        ["Configuration", "Family", "Spearman ρ [95% CI]", "Top-5 Jaccard", "Cosine", "Local top-3 Jaccard"],
        rows,
        widths=[1.2, 0.9, 1.8, 0.9, 0.8, 1.1],
        align_right_from=2,
    )
    r.figure(
        "fig:stab",
        FIGS / "fig_stability_curves.png",
        "Global explanation stability as damage grows",
        note="Solid lines are built-in explanations, dashed lines TreeSHAP and dotted lines LIME.",
    )
    r.p(
        f"Stability differed significantly between configurations (Friedman {friedman_text(fr)}). Figure "
        f"{r.ref('fig:ranks')} shows the mean ranks with the Nemenyi critical difference of "
        f"{f2(fr['critical_difference'])}, and Figure {r.ref('fig:heat')} shows every configuration in every "
        "scenario.",
        align="justify",
    )
    r.figure(
        "fig:ranks", FIGS / "fig_mean_ranks.png", "Mean stability rank per configuration (1 = most stable)", width=5.2
    )
    r.figure("fig:heat", FIGS / "fig_heatmap.png", "Mean Spearman ρ by configuration and scenario")
    w = D.t("T6")
    rows = [
        (
            f"{x.A} vs {x.B}",
            f3(x.mean_a),
            f3(x.mean_b),
            f1(x.W),
            pnum(x.p_holm),
            f2(x.r_rb),
            "yes" if x.significant else "no",
        )
        for x in w.itertuples()
    ]
    nsig = int(w.significant.sum())
    nonsig = [f"{x.A} vs {x.B}" for x in w.itertuples() if not x.significant]
    r.p(
        f"Table {r.ref('tab:pairs')} gives the planned comparisons. {words(nsig).capitalize()} of {len(w)} pairs "
        f"differed significantly after Holm correction; the exception was {join(nonsig)}, whose means were almost "
        "identical. EBM was significantly more stable than both XGBoost configurations but significantly less stable "
        "than both Random Forest configurations.",
        align="justify",
    )
    _pair = {(x.A, x.B): x for x in w.itertuples()}
    for a, b, sign in (("EBM", "XGB-SHAP", 1), ("EBM", "XGB-LIME", 1), ("EBM", "RF-SHAP", -1), ("EBM", "RF-LIME", -1)):
        x = _pair[(a, b)]
        check(bool(x.significant) and (x.mean_a - x.mean_b) * sign > 0, f"{a} vs {b} direction")
    r.table(
        "tab:pairs",
        "Planned pairwise comparisons of stability (Wilcoxon signed-rank, Holm-corrected)",
        ["Comparison", "Mean ρ (first)", "Mean ρ (second)", "W", "Holm p", "r", "Significant"],
        rows,
        widths=[1.9, 0.9, 0.9, 0.7, 0.8, 0.7, 0.8],
        note="r is the matched-pairs rank-biserial correlation; positive when the first configuration is more stable.",
    )
    deg = D.t("T15")
    d20 = deg[deg.level == 20].set_index("cfg")
    worse = [c for c in CONFIGS if d20.loc[c, "missing"] < d20.loc[c, "noise"]]
    comb = [c for c in CONFIGS if d20.loc[c, "combined"] <= min(d20.loc[c, "missing"], d20.loc[c, "noise"])]
    rows = [(c, f3(d20.loc[c, "missing"]), f3(d20.loc[c, "noise"]), f3(d20.loc[c, "combined"])) for c in CONFIGS]
    r.h(3, "Which kind of damage hurts explanations most")
    r.p(
        f"At the 20% level, missing values reduced stability more than noise for {words(len(worse))} of "
        f"{words(len(CONFIGS))} configurations, and the combined damage was the most harmful for "
        f"{words(len(comb))} of them (Table {r.ref('tab:type')}). Gaussian noise at up to 20% of a feature's standard "
        "deviation left most rankings nearly intact, while removing and imputing a fifth of the cells moved them "
        "visibly.",
        align="justify",
    )
    check(len(worse) == len(CONFIGS), "missing worse than noise for all at 20%")
    r.table(
        "tab:type",
        "Mean Spearman ρ at the 20% level by type of damage",
        ["Configuration", "20% missing", "20% noise", "20% + 20%"],
        rows,
        widths=[1.8, 1.5, 1.5, 1.5],
    )
    kw = D.t("T4").set_index("cfg")
    r.h(3, "Agreement across repeats")
    k0 = kw.loc[list(CONFIGS), "S0_baseline"]
    k4 = kw.loc[list(CONFIGS), "S4_miss30"]
    r.p(
        f"Kendall's W measures how consistently the repeats of one scenario rank the features. At the clean "
        f"baseline, W ranged from {f3(k0.min())} ({k0.idxmin()}) to {f3(k0.max())} ({k0.idxmax()}); at 30% missing it "
        f"fell to between {f3(k4.min())} and {f3(k4.max())} (Figure {r.ref('fig:kw')}). Degradation therefore also "
        "made explanations less reproducible across train–test splits.",
        align="justify",
    )
    check(bool((k4 < k0).all()), "W falls from S0 to S4 for every configuration")
    r.figure("fig:kw", FIGS / "fig_kendall_w.png", "Kendall's W across repeats by scenario", width=5.6)
    by_dataset_ranking(r, D)


def by_dataset_ranking(r: Report, D: Data) -> None:
    """The 33 test blocks are not independent (levels of one damage type share a dataset), so check that the
    configuration ranking holds within every dataset instead of relying on the pooled p-values alone."""
    t2b = D.t("T2b")
    t2b = t2b[t2b.cfg.isin(CONFIGS)].copy()
    t2b["mean"] = t2b[DEGRADED].mean(axis=1)
    by = t2b.pivot(index="cfg", columns="dataset", values="mean").loc[list(CONFIGS)]
    rank = by.rank(ascending=False)
    k, n = rank.shape[1], rank.shape[0]
    tot = rank.sum(axis=1)
    w = 12 * ((tot - tot.mean()) ** 2).sum() / (k**2 * (n**3 - n))
    names = {"breast_cancer": "Breast Cancer", "heart_disease": "Heart Disease", "wine_quality": "Wine Quality"}
    first = rank.idxmin()
    last = rank.idxmax()
    check(first.nunique() == 1 and last.nunique() == 1, "same first and last configuration in every dataset")
    r.h(3, "Consistency across datasets")
    r.p(
        "The Friedman blocks are not fully independent, because the levels of one type of damage share a dataset, "
        "so the pooled p-values above may be optimistic. A stricter check is whether the ranking holds within each "
        f"dataset separately (Table {r.ref('tab:bydata')}). It does: {first.iloc[0]} ranked first and "
        f"{last.iloc[0]} last in all three datasets, and the agreement between the three dataset rankings was "
        f"Kendall's W = {f3(w)}.",
        align="justify",
    )
    check(w > 0.8, "rankings agree across datasets")
    rows = [(c, *[f"{f3(by.loc[c, d])} (#{int(rank.loc[c, d])})" for d in by.columns]) for c in CONFIGS]
    r.table(
        "tab:bydata",
        "Mean Spearman ρ over degraded scenarios by dataset (rank in brackets)",
        ["Configuration", *[names.get(d, d) for d in by.columns]],
        rows,
        widths=[1.6, 1.7, 1.7, 1.7],
    )


def rq3(r: Report, D: Data) -> None:
    S = D.S["rq3"]
    h3 = next(h for h in D.S["hypotheses"] if h["id"] == "H3")
    r.h(2, "5.3 RQ3: Do explanations change faster than predictions?")
    rows = [
        (t["cfg"], f2(t["mean_stability_loss"]), f2(t["mean_f1_loss"]), f1(t["W"]), pnum(t["p_holm"]), f2(t["r_rb"]))
        for t in h3["tests"]
    ]
    r.p(
        f"For each configuration and block, stability loss was defined as (1 − ρ) × 100 and performance loss as the "
        f"relative F1 drop in percent. Stability loss was significantly larger than F1 loss for {S['n_faster']} of "
        f"{S['n_configs']} configurations (one-sided Wilcoxon, Holm), with a median ratio of "
        f"{f1(S['median_loss_ratio'])} to 1 (Table {r.ref('tab:h3')}). The two losses are on different scales, so the "
        "ratio should be read as an order of magnitude. The scale-free AUDC values point the same way: averaged over "
        f"configurations, the area under the F1 curve for missing values was {f3(D.t('T5').audc_f1_missing.mean())}, "
        f"against {f3(D.t('T5').audc_missing.mean())} under the stability curve.",
        align="justify",
    )
    r.table(
        "tab:h3",
        "Stability loss compared with F1 loss (H3 tests)",
        ["Configuration", "Stability loss", "F1 loss (%)", "W", "Holm p", "r"],
        rows,
        widths=[1.6, 1.1, 1.1, 0.9, 1.0, 0.8],
    )
    dec = pd.DataFrame(S["decoupling"]).set_index("cfg")
    lo, hi = dec.decoupling.idxmin(), dec.decoupling.idxmax()
    r.p(
        f"Decoupling makes the same point locally. Among test instances whose prediction did not change, "
        f"{pct(dec.decoupling.min())} ({lo}) to {pct(dec.decoupling.max())} ({hi}) had a changed local explanation "
        f"(Figure {r.ref('fig:dec')}). Table {r.ref('tab:dec')} shows how this depends on the rule: counting any change "
        f"in the top-3 set, as the pilot did, gives {pct(dec.decoupling_any.min())} to {pct(dec.decoupling_any.max())}; "
        f"counting only a change of the top-1 feature gives {pct(dec.decoupling_top1.min())} to "
        f"{pct(dec.decoupling_top1.max())}. The order of configurations is similar under all three rules.",
        align="justify",
    )
    rows = [
        (c, pct(dec.loc[c, "decoupling"]), pct(dec.loc[c, "decoupling_any"]), pct(dec.loc[c, "decoupling_top1"]))
        for c in dec.index
    ]
    r.table(
        "tab:dec",
        "Decoupling rate under three definitions of a changed local explanation",
        ["Configuration", "Main rule", "Any top-3 change", "Top-1 change only"],
        rows,
        widths=[1.8, 1.5, 1.7, 1.7],
        note=f"Main rule: top-1 feature changed or top-3 Jaccard < {D.S['meta']['decoupling_threshold']}. "
        "The Decision Tree has no local explanation.",
    )
    fl = D.t("T10")
    seed = fl[fl.kind == "lime_seed"].set_index("cfg")
    refit = fl[fl.kind == "refit"].set_index("cfg")
    t1 = D.t("T1").set_index("cfg")
    r.figure("fig:dec", FIGS / "fig_decoupling_floor.png", "Decoupling rate and the LIME and refit noise floors")
    lime_txt = join([f"{c} {f3(seed.loc[c, 'spearman'])} against {f3(t1.loc[c, 'spearman'])}" for c in LIME_CONFIGS])
    r.p(
        f"The noise floors show that this change is mostly caused by the data, not by randomness. Re-running LIME with "
        f"a new seed on the same clean model kept rankings almost identical (mean ρ: {lime_txt} under degradation). "
        f"Retraining the same model on the same clean data with a new seed also changed little, except for EBM, "
        f"whose refit floor was ρ = {f3(refit.loc['EBM', 'spearman'])}, so part of EBM's instability comes from its own "
        "training randomness.",
        align="justify",
    )
    for c in LIME_CONFIGS:
        check(seed.loc[c, "spearman"] > t1.loc[c, "spearman"], f"LIME floor above data-induced stability for {c}")
    check(refit.loc["EBM", "spearman"] == refit.drop("LR-coef").spearman.min(), "EBM has the lowest refit floor")


def rq4(r: Report, D: Data) -> None:
    S = D.S["rq4"]
    r.h(2, "5.4 RQ4: The accuracy–stability trade-off")
    best = pd.DataFrame(S["best_per_scenario"])
    best["order"] = best.scenario.map(SCEN.index)
    best = best.sort_values("order")
    counts = best.cfg.value_counts()
    top = counts.index[0]
    rows = [
        (sid(x.scenario), _label(x.scenario), x.cfg, f3(x.f1), f3(x.spearman), ", ".join(S["pareto"][x.scenario]))
        for x in best.itertuples()
    ]
    r.p(
        f"{S['rule']} Figure {r.ref('fig:front')} plots mean F1 against mean ρ for every configuration and scenario. "
        f"{top} gave the best trade-off in {counts[top]} of {len(best)} degraded scenarios and was Pareto-optimal in "
        f"{sum(top in v for v in S['pareto'].values())}; "
        + join([f"{c} was best in {n}" for c, n in counts.items() if c != top])
        + f" (Table {r.ref('tab:best')}).",
        align="justify",
    )
    noise = best[best.scenario.str.contains("noise")]
    check(set(noise.cfg) == {"LR-coef"}, "LR-coef best in every noise-only scenario")
    r.p(
        "The pattern follows the type of damage. Under noise alone, Logistic Regression was the best trade-off in "
        "every scenario: its accuracy was the highest and its coefficients barely moved. Once values were missing, "
        f"{top} usually took over, because its explanations were the most stable while its F1 stayed close to the "
        "best.",
        align="justify",
    )
    r.table(
        "tab:best",
        "Best trade-off and Pareto-optimal configurations per scenario",
        ["ID", "Scenario", "Best", "F1", "ρ", "Pareto-optimal"],
        rows,
        widths=[0.5, 2.0, 0.9, 0.6, 0.6, 2.1],
        align_right_from=None,
        size=9,
    )
    r.figure("fig:front", FIGS / "fig_frontier.png", "Accuracy–stability frontier per scenario")
    flips = S["stability_order_flips"]
    r.p(
        f"The proposal asked whether advantages reverse as degradation grows. Comparing the stability order at low "
        f"({', '.join(sid(s) for s in S['low_scenarios'])}) and high ({', '.join(sid(s) for s in S['high_scenarios'])}) "
        f"degradation, {words(len(flips))} pair of configurations swapped places: "
        + join([f"{a} and {b}" for a, b in flips])
        + ". The two were within a few thousandths of each other "
        "throughout, so this is a swap between near-equals rather than a real reversal. Every other ordering held.",
        align="justify",
    )
    check(len(flips) == 1, "exactly one flip")
    t1 = D.t("T1").set_index("cfg")
    a, b = flips[0]
    check(abs(t1.loc[a, "spearman"] - t1.loc[b, "spearman"]) < 0.01, "flipped pair are near-equal overall")


def sensitivity(r: Report, D: Data) -> None:
    t = D.t("T16")
    r.h(2, "5.5 Sensitivity checks")
    mar = t[t.comparison == "MAR vs MCAR"]
    knn = t[t.comparison == "KNN vs median"]
    mar_sig = list(mar[mar.p_holm < 0.05].cfg)
    knn_sig = list(knn[knn.p_holm < 0.05].cfg)
    r.p(
        f"Two design choices were checked at the 20% missing level (Table {r.ref('tab:sens')}). Missing values that "
        f"depend on an observed feature (MAR) gave lower stability than MCAR for every configuration, by "
        f"{f3(-mar.mean_diff.max())} to {f3(-mar.mean_diff.min())} in ρ; after Holm correction the difference was "
        f"significant only for {join(mar_sig) if mar_sig else 'none'}. Replacing median imputation with KNN imputation "
        f"made no significant difference for any configuration. The main conclusions therefore do not depend on the "
        f"imputer, and MAR damage is, if anything, slightly harder on explanations than MCAR damage.",
        align="justify",
    )
    check(bool((mar.mean_diff < 0).all()), "MAR lower than MCAR for all")
    check(not knn_sig, "no KNN difference significant")
    rows = [(x.comparison, x.cfg, f3(x.mean_a), f3(x.mean_b), pnum(x.p), pnum(x.p_holm)) for x in t.itertuples()]
    r.table(
        "tab:sens",
        "Sensitivity checks at 20% missing (Wilcoxon, Holm within each check)",
        ["Check", "Configuration", "Mean ρ (first)", "Mean ρ (second)", "p", "Holm p"],
        rows,
        widths=[1.4, 1.3, 1.1, 1.1, 0.8, 0.8],
        align_right_from=2,
        size=9,
    )
    model_or_explainer(r, D)


def model_or_explainer(r: Report, D: Data) -> None:
    """Each built-in explanation belongs to a different model, so 'built-in vs post-hoc' is confounded with the
    model. Permutation importance applies one explainer to every model and so separates the two."""
    pi = D.t("T11").set_index("cfg")["spearman"]
    t1 = D.t("T1").set_index("cfg")["spearman"]
    own = {m: [c for c in CONFIGS if CONFIG_MODEL[c] == m] for m in MODELS}
    best_own = {m: max(t1[c] for c in cs) for m, cs in own.items()}
    pim = {m: pi[f"PI-{m}"] for m in MODELS}
    r_own = pd.Series(best_own).rank(ascending=False)
    r_pi = pd.Series(pim).rank(ascending=False)
    r.h(3, "Is it the model or the explainer?")
    r.p(
        "Each built-in explanation belongs to a different model, so the comparison between families is also a "
        "comparison between models. Permutation importance separates the two, because it explains every model in the "
        f"same way (Table {r.ref('tab:pi')}). Under this common yardstick, Logistic Regression was the most stable "
        f"model (ρ = {f3(pim['LR'])}) and the Random Forest only #{int(r_pi['RF'])} (ρ = {f3(pim['RF'])}), well below "
        f"RF-SHAP ({f3(t1['RF-SHAP'])}). For Logistic Regression the model's own coefficients and permutation importance "
        f"were almost equally stable ({f3(t1['LR-coef'])} against {f3(pim['LR'])}). The Random Forest's lead in Table "
        f"{r.ref('tab:stab')} therefore comes largely from how TreeSHAP and LIME aggregate attributions over many "
        "trees and instances, not from the forest's predictions being more robust.",
        align="justify",
    )
    check(r_pi.idxmin() == "LR", "LR most stable under permutation importance")
    check(pim["RF"] < t1["RF-SHAP"] - 0.05, "PI-RF clearly below RF-SHAP")
    check(abs(t1["LR-coef"] - pim["LR"]) < 0.01, "LR own vs PI close")
    rows = [
        (
            MODEL_LABEL[m],
            ", ".join(f"{c} {f3(t1[c])}" for c in own[m]),
            f"#{int(r_own[m])}",
            f3(pim[m]),
            f"#{int(r_pi[m])}",
        )
        for m in MODELS
    ]
    r.table(
        "tab:pi",
        "Stability of each model's own explanations and of permutation importance (mean Spearman ρ)",
        ["Model", "Own explanation(s)", "Rank", "Permutation importance", "Rank"],
        rows,
        widths=[1.6, 2.4, 0.6, 1.4, 0.7],
        align_right_from=2,
    )


def hypotheses(r: Report, D: Data) -> None:
    H = {h["id"]: h for h in D.S["hypotheses"]}
    r.h(2, "5.6 Hypothesis verdicts")
    h1 = H["H1"]["tests"]
    passed = [f"{t['built_in']} vs {t['lime']}" for t in h1 if t["passes"]]
    failed = [t for t in h1 if not t["passes"]]
    h2 = {t["cfg"]: t for t in H["H2"]["tests"]}
    rows = [
        (
            "H1",
            H["H1"]["verdict"],
            f"{len(passed)} of {len(h1)} pairs passed ({join(passed)}). "
            + "; ".join(
                f"{t['built_in']} was less stable than {t['lime']} on average ({f3(t['mean_a'])} vs "
                f"{f3(t['mean_b'])}) and higher in only {t['levels_higher']} of {t['n_levels']} scenarios"
                for t in failed
            )
            + ".",
        ),
        (
            "H2",
            H["H2"]["verdict"],
            "; ".join(
                f"{c}: low-degradation gap to EBM {f3(t['low']['abs_mean_diff'])} (Holm p {pnum(t['low']['p_holm'])}), "
                f"high {f3(t['high']['abs_mean_diff'])} (Holm p {pnum(t['high']['p_holm'])}); comparable at low: "
                f"{'yes' if t['comparable_low'] else 'no'}, diverges at high: {'yes' if t['diverges_high'] else 'no'}"
                for c, t in h2.items()
            )
            + ".",
        ),
        (
            "H3",
            H["H3"]["verdict"],
            f"Stability loss exceeded F1 loss significantly for "
            f"{sum(t['passes'] for t in H['H3']['tests'])} of {len(H['H3']['tests'])} configurations.",
        ),
    ]
    r.p(f"Table {r.ref('tab:hyp')} applies the pre-registered rules from Section 3.9.", align="justify")
    r.table(
        "tab:hyp",
        "Hypothesis verdicts",
        ["Hypothesis", "Verdict", "Evidence"],
        rows,
        widths=[0.9, 1.2, 4.6],
        align_right_from=None,
    )
    rf = h2["RF-SHAP"]
    check(not rf["comparable_low"] and rf["low"]["abs_mean_diff"] < 0.06, "RF-SHAP narrowly misses the 0.05 margin")
    r.p(
        f"H2 deserves a comment. RF-SHAP's gap to EBM at low degradation was {f3(rf['low']['abs_mean_diff'])}, just "
        "above the 0.05 margin the rule set in advance, and in RF-SHAP's favour. The rule is applied as written, so "
        "RF-SHAP does not count as comparable at low degradation even though it is close.",
        align="justify",
    )


def extension(r: Report, D: Data) -> None:
    """5.7: heavier damage and a larger dataset, run after the main study and kept apart from its tests."""
    from scipy.stats import kendalltau  # noqa: PLC0415

    X, cfg = D.ext["S"], D.ext["cfg"]
    T = D.ext["T"]
    scen = {s["name"]: s for s in cfg["scenarios"]}
    label = {
        n: " and ".join(
            p
            for p in (
                f"{round(s.get('missing', 0) * 100)}% missing" if s.get("missing") else "",
                f"{round(s.get('noise', 0) * 100)}% noise" if s.get("noise") else "",
            )
            if p
        )
        or "clean baseline"
        for n, s in scen.items()
    }
    heavy = [
        n
        for n, s in scen.items()
        if max(s.get("missing", 0), s.get("noise", 0)) >= 0.5
        or (s.get("missing", 0) >= 0.3 and s.get("noise", 0) >= 0.3)
    ]
    t2 = T["T2"].set_index("cfg")
    t1x = T["T1"].set_index("cfg")["spearman"]
    t1m = D.t("T1").set_index("cfg")["spearman"]
    tau = kendalltau([t1m[c] for c in CONFIGS], [t1x[c] for c in CONFIGS]).statistic
    fr = X["rq2"]["friedman_stability"]
    rk = X["rq2"]["ranking"]
    check(tau >= 0.7, "extension ranking agrees closely with the main study")
    r.h(2, "5.7 Extension: heavier damage and a larger dataset")
    r.p(
        "The main study used damage of up to 30% missing values and 20% noise, under which F1 barely moved. To test "
        "whether the conclusions hold under heavier damage and on a larger, wider dataset, an extension study was run "
        "after the main study. It is reported separately and was not part of the pre-registered hypothesis tests. It "
        f"used {len(cfg['datasets'])} datasets, adding Spambase {r.c('hopkins1999')} (4,210 unique e-mails, 57 "
        f"numeric features) to the three main datasets, and {len(scen)} scenarios, adding "
        + join([label[n] for n in heavy])
        + f", with the same models, {cfg['repeats']} repeats and settings: {X['meta']['n_jobs']} training runs in all.",
        align="justify",
    )
    rows = []
    for c in CONFIGS:
        rows.append((c, *[f3(t2.loc[c, n]) for n in scen if n != "S0_baseline"]))
    r.table(
        "tab:ext",
        "Extension study: mean Spearman ρ by configuration and scenario (four datasets)",
        [
            "Configuration",
            *[label[n].replace(" missing", " miss.").replace(" noise", " noise") for n in scen if n != "S0_baseline"],
        ],
        rows,
        widths=[1.2] + [5.5 / (len(scen) - 1)] * (len(scen) - 1),
        size=8,
    )
    f1drop = X["rq1"]["max_mean_f1_drop_pct"]
    worst_m, worst_s = X["rq1"]["worst"]
    r.p(
        f"Heavier damage moved accuracy more, but still far less than explanations: the largest mean relative F1 drop "
        f"was {pct(f1drop)} ({worst_m} under {label[worst_s]}), against {pct(D.S['rq1']['max_mean_f1_drop_pct'])} in "
        f"the main study. Configurations again differed in stability (Friedman {friedman_text(fr)}). {rk[0]['cfg']} was "
        f"the most stable (mean ρ = {f3(rk[0]['spearman'])}) and {rk[-1]['cfg']} the least ({f3(rk[-1]['spearman'])}). "
        f"Stability fell faster than F1 for {X['rq3']['n_faster']} of {X['rq3']['n_configs']} configurations, with a "
        f"median loss ratio of {f1(X['rq3']['median_loss_ratio'])} to 1 (main study: "
        f"{f1(D.S['rq3']['median_loss_ratio'])}). The order of the seven configurations agreed closely with the main "
        f"study (Kendall's τ = {f2(tau)} between the two rankings).",
        align="justify",
    )
    t2b = T["T2b"]
    sp = t2b[(t2b.dataset == "spambase") & t2b.cfg.isin(CONFIGS)].copy()
    deg = [n for n in scen if n != "S0_baseline" and n in sp.columns]
    sp["mean"] = sp[deg].mean(axis=1)
    sp = sp.set_index("cfg")["mean"].sort_values(ascending=False)
    pi = T["T11"].set_index("cfg")["spearman"]
    pim = {m: pi.get(f"PI-{m}") for m in MODELS}
    best_pi = max((m for m in MODELS if pim[m] is not None), key=lambda m: pim[m])
    r.p(
        f"On Spambase alone, {sp.index[0]} was the most stable configuration (mean ρ = {f3(sp.iloc[0])}) and "
        f"{sp.index[-1]} the least ({f3(sp.iloc[-1])}). Under the common yardstick of permutation importance, "
        f"{MODEL_LABEL[best_pi]} was the most stable model in the extension (ρ = {f3(pim[best_pi])}). Figure "
        f"{r.ref('fig:ext')} shows the stability curves up to 50% damage.",
        align="justify",
    )
    fig = D.ext["figs"] / "fig_stability_curves.png"
    if fig.exists():
        r.figure("fig:ext", fig, "Extension study: global explanation stability up to 50% damage")


# ---------------------------------------------------------------- chapter 6


def chapter6(r: Report, D: Data) -> None:
    S = D.S
    t1 = D.t("T1").set_index("cfg")
    fam = S["rq2"]["family_means"]
    H = {h["id"]: h for h in S["hypotheses"]}
    r.h(1, "6 Discussion")
    r.h(2, "6.1 Answering the research question")
    r.p(
        "The main question was how the stability of built-in explanations compares with that of post-hoc SHAP and "
        "LIME explanations when training data degrade. Neither family is uniformly more stable: what matters is the "
        "pairing of a model with its explainer. "
        f"Post-hoc configurations were more stable on average ({f3(fam['Post-hoc'])} against {f3(fam['Built-in'])}), "
        "but only because the Random Forest explanations were very stable and the Decision Tree very unstable. "
        "Logistic Regression coefficients and EBM term importance were as stable as, or more stable than, every "
        "XGBoost explanation, and less stable than both Random Forest explanations. Within one model, the choice "
        f"between SHAP and LIME mattered little: RF-SHAP and RF-LIME differed by "
        f"{f3(t1.loc['RF-SHAP', 'spearman'] - t1.loc['RF-LIME', 'spearman'])} in mean ρ, and XGB-SHAP and XGB-LIME by "
        f"{_diff(t1.loc['XGB-SHAP', 'spearman'], t1.loc['XGB-LIME', 'spearman'])}. Held to a common yardstick, "
        "permutation importance, Logistic Regression was the most stable model, so the Random Forest's lead is a "
        "property of the forest explained by TreeSHAP or LIME rather than of the forest alone (Section 5.5).",
        align="justify",
    )
    r.p(
        f"The second part of the gap was the accuracy cost. Under the degradation studied here, accuracy barely moved "
        f"(at most {pct(S['rq1']['max_mean_f1_drop_pct'])} mean F1), so the trade-off is decided mainly by stability. "
        "Explanations changed one to two orders of magnitude more than predictions, and a large share of unchanged "
        "predictions came with a different local explanation. A model can therefore pass an accuracy check after its "
        f"data change while its explanations have shifted materially. {r.c('masood2026', narrative=True)} reached a "
        "related conclusion for distribution shift: batch-level audits of attribution profiles tracked the realised "
        "error and exposed changes in which features a model relied on, which confidence scores alone did not show.",
        align="justify",
    )
    r.h(2, "6.2 The hypotheses")
    r.p(
        f"H1 was {H['H1']['verdict']}. Built-in explanations beat LIME on XGBoost but not on the Random Forest: RF-LIME "
        "was more stable than both EBM and Logistic Regression. The hypothesis assumed that LIME's random sampling "
        "would dominate; the noise floor shows that LIME's own randomness was small at 800 samples, so its stability "
        f"mostly reflects the model it explains. H2 was {H['H2']['verdict']}: XGB-SHAP behaved as predicted, close to "
        "EBM at low degradation and diverging at high degradation, while RF-SHAP was more stable than EBM throughout "
        f"and narrowly missed the comparability margin. H3 was {H['H3']['verdict']}, for every configuration.",
        align="justify",
    )
    r.h(2, "6.3 Comparison with earlier studies")
    st = t1.loc["RF-SHAP", "spearman"] - t1.loc["RF-LIME", "spearman"]
    r.p(
        f"{r.c('qureshi2026', narrative=True)} compared EBM's native explanations with SHAP and LIME on healthcare "
        "data but tested robustness only by jittering the inputs of a fixed model. Retraining on degraded data, as "
        "here, is a harder test: EBM's term importance stayed reasonably stable but was clearly less stable than "
        "TreeSHAP on a Random Forest, and part of its change came from its own training randomness.",
        align="justify",
    )
    r.p(
        f"{r.c('stow2026', narrative=True)} found SHAP more stable than LIME under noise and missing values. This "
        f"study agrees for the Random Forest, where RF-SHAP was significantly more stable than RF-LIME, although the "
        f"gap was small ({f3(st)} in ρ), and does not find it for XGBoost, where the two were indistinguishable. Which "
        "post-hoc method is more stable depends on the model being explained.",
        align="justify",
    )
    r.p(
        f"{r.c('stow2025', narrative=True)} measured SHAP stability for Logistic Regression, Random Forest and XGBoost "
        "under a single mild corruption (5% of rows removed plus Gaussian noise) and also found the Random Forest the "
        "most stable. This study confirms that ordering across eleven progressive scenarios and adds what that study "
        "did not include: the built-in explanations of interpretable models, LIME, local explanations and the noise "
        "floors.",
        align="justify",
    )
    lr = next(t for t in H["H3"]["tests"] if t["cfg"] == "LR-coef")
    r.p(
        f"{r.c('yadav2026', narrative=True)} reported that SHAP rankings of Logistic Regression degrade faster than "
        "its accuracy under noisy training data. The same holds here for Logistic Regression's own coefficients "
        f"(stability loss {f2(lr['mean_stability_loss'])} against F1 loss {f2(lr['mean_f1_loss'])}, Holm "
        f"{pval(lr['p_holm'])}), and it extends to every configuration and to missing values as well as noise. The "
        f"agreement between repeated runs found by {r.c('hwang2026', narrative=True)} to be imperfect for SHAP is "
        "consistent with the refit floors here, which were close to but below 1 for every tree model.",
        align="justify",
    )
    r.h(2, "6.4 Why the configurations behave as they do")
    t2b = D.t("T2b")
    t2b["mean"] = t2b[DEGRADED].mean(axis=1)
    by = t2b.pivot(index="cfg", columns="dataset", values="mean")
    pi = D.t("T11").set_index("cfg")
    r.p(
        ("b", "Random Forest with TreeSHAP. "),
        "A forest averages hundreds of trees, each grown on a bootstrap sample "
        "with a random subset of features. When data change, individual trees change, but their average changes much "
        f"less {r.c('breiman2001')}. TreeSHAP then averages attributions over every tree and every test instance "
        f"{r.c('lundberg2020')}, which smooths further. Permutation importance of the same forests was clearly less "
        f"stable (ρ = {f3(pi.loc['PI-RF', 'spearman'])}), which shows that the aggregation inside TreeSHAP contributes "
        "to the stability, not only the forest.",
        align="justify",
    )
    r.p(
        ("b", "EBM. "),
        "EBM fits one shape function per feature by cycling through features with a small learning "
        "rate. When features are strongly correlated, credit can move between them from one fit to the next. This is "
        f"visible by dataset: EBM's mean ρ was {f3(by.loc['EBM', 'breast_cancer'])} on Breast Cancer, whose 30 features "
        f"are highly correlated, against {f3(by.loc['EBM', 'wine_quality'])} on Wine Quality. Imputing missing values "
        "with the median also creates flat regions in the shape functions, which shifts importance. The refit floor "
        "shows that some of this movement happens even on clean data.",
        align="justify",
    )
    check(by.loc["EBM", "breast_cancer"] < by.loc["EBM", "wine_quality"], "EBM least stable on breast cancer")
    r.p(
        ("b", "XGBoost. "),
        "Boosting builds trees in sequence, each correcting the last, and tends to pick one of "
        "several correlated features and ignore the others. Small data changes can switch which feature is picked, so "
        "both SHAP and LIME explanations of XGBoost inherit that instability. That the two explainers agree so closely "
        "on XGBoost supports this reading: the instability is in the model, not the explainer. "
        f"{r.c('caraker2026', narrative=True)} describe this as first-mover bias: sequential residual fitting "
        "concentrates SHAP importance on whichever correlated feature is chosen first. Consistent with that mechanism, "
        "both XGBoost configurations were least stable on Breast Cancer, the dataset with the most correlated features "
        f"(XGB-SHAP {f3(by.loc['XGB-SHAP', 'breast_cancer'])}, XGB-LIME {f3(by.loc['XGB-LIME', 'breast_cancer'])}).",
        align="justify",
    )
    for c in ("XGB-SHAP", "XGB-LIME"):
        check(by.loc[c].idxmin() == "breast_cancer", f"{c} least stable on breast cancer")
    r.p(
        ("b", "Decision Tree. "),
        "A shallow tree uses only a few features, so most features have zero importance and "
        "the ranking among them is decided by ties. A small change in the data can replace the root split and change "
        f"the whole ranking, a known weakness of impurity-based importance {r.c('strobl2007')}. Its mean ρ was lowest "
        f"on Breast Cancer ({f3(by.loc['DT-imp', 'breast_cancer'])}).",
        align="justify",
    )
    check(by.loc["DT-imp"].idxmin() == "breast_cancer", "DT least stable on breast cancer")
    r.p(
        ("b", "Logistic Regression. "),
        "Tuning chose strong L2 regularisation on every dataset, and shrunken "
        "coefficients move less when the data change. Noise barely affected the coefficients, which is why Logistic "
        "Regression gave the best trade-off in every noise-only scenario.",
        align="justify",
    )
    check(all(v["LR"]["params"]["C"] <= 0.1 for v in D.tuned.values()), "LR strongly regularised on every dataset")
    r.h(2, "6.5 Practical guidance")
    r.bullets(
        [
            "Test explanation stability as part of model validation. Accuracy alone does not reveal when explanations "
            "change; here they changed many times more than F1.",
            "When a tree ensemble is acceptable, a Random Forest explained with TreeSHAP gave the most stable global "
            "explanations and the best trade-off in most scenarios with missing values, partly because TreeSHAP averages "
            "over many trees and instances.",
            "When an interpretable model is required, a regularised Logistic Regression was stable, accurate and the best "
            "choice under measurement noise. EBM was a reasonable second choice, but its importance should be averaged over "
            "several fits.",
            "Do not rely on the impurity importance of a single shallow decision tree.",
            "For XGBoost, expect explanations to move under data changes whichever explainer is used.",
            "Report local explanations with caution: even the most stable configuration changed the local explanation of a "
            "substantial share of instances whose prediction did not change. The decoupling rate is a cheap signal to "
            "monitor after retraining.",
            "Missing values were more harmful to explanations than Gaussian noise, so data cleaning that reduces "
            "missingness also protects explanations.",
        ]
    )


# ---------------------------------------------------------------- chapter 7


def chapter7(r: Report, D: Data) -> None:
    r.h(1, "7 System Testing and Evaluation")
    r.h(2, "7.1 Test strategy")
    r.p(
        "Testing was automated at four levels: unit and integration tests of the engine and the back end (pytest), "
        "unit and component tests of the front end (Vitest and Testing Library), end-to-end tests of the whole system "
        "in a real browser (Playwright), and accessibility and performance audits (axe-core and Lighthouse). Linting "
        "(Ruff, ESLint), type checking (mypy, TypeScript) and formatting (Prettier) were run on every change. Table "
        f"{r.ref('tab:suites')} in Appendix B lists the latest run of each suite.",
        align="justify",
    )
    eng = D.ev("coverage_engine.json")["totals"]["percent_covered"]
    be = D.ev("coverage_backend.json")["totals"]["percent_covered"]
    fe = D.ev("coverage_frontend.json")["total"]["lines"]["pct"]
    r.h(2, "7.2 Engine and back end")
    r.p(
        f"The engine tests cover degradation rates and mechanisms, leakage control (the preprocessor is fitted on "
        "training data only and the test set is never modified), explanation shapes and normalisation, every metric "
        "and statistical test against reference implementations, the hypothesis rules, determinism across processes, "
        f"and a small end-to-end study. Line coverage was {pct(eng)}. The back-end tests cover every endpoint, upload "
        "validation, job queueing, cancellation and failure, server-sent events, exports, rate limiting and the "
        f"retention sweep, with line coverage of {pct(be)}.",
        align="justify",
    )
    r.h(2, "7.3 Front end and accuracy of displayed results")
    vt = D.ev("vitest.json")
    r.p(
        f"{vt['numTotalTests']} unit and component tests cover the data schemas and API client (against a fake "
        "server, including its error messages), the experiment draft, every page, the navigation shell, the charts and "
        "the run dashboard with simulated live progress. One test, required by the project brief, checks that every "
        "benchmark number shown in the interface equals the value in the engine's summary.json, so the website cannot "
        f"show different results from this report. Line coverage of the front-end code was {pct(fe)}, and the build "
        "fails if it drops below 80%.",
        align="justify",
    )
    check(fe >= 80, "frontend line coverage meets the CI threshold")
    r.h(2, "7.4 End-to-end tests")
    pw = D.ev("playwright.json")["stats"]
    r.p(
        "The main end-to-end test drives a production build against a real back end with an empty data folder. It "
        "uploads a CSV file, chooses the target, adds a scenario in the Degradation lab, selects a model, starts a run, "
        "waits for live progress to finish, checks the dashboard, downloads the PDF report and checks that it is a "
        "valid PDF, and confirms that the run appears on the export page. A second test checks the security headers "
        "and that the Content Security Policy blocks nothing the application needs. "
        f"All {pw['expected']} Playwright tests passed in the latest run, with {pw['unexpected']} failures.",
        align="justify",
    )
    r.h(2, "7.5 Accessibility")
    r.p(
        "The interface was built to WCAG 2.1 AA. Automated axe-core checks run on all ten pages in both the light and "
        "the dark theme, on every tab of the findings page and on each step of the end-to-end flow, including the "
        "finished dashboard. These checks found real problems during development (low-contrast text in inactive tabs "
        "and on selected cards, an unlabelled file input, an invalid definition list and low-contrast heatmap numbers), "
        "which were fixed. Every chart has a text summary and a table view, colour is never the only way information "
        "is shown, and all controls work from the keyboard.",
        align="justify",
    )
    r.h(2, "7.6 Performance")
    lh = D.ev("lighthouse.json")
    rows = [
        (
            x["page"],
            str(x["scores"]["performance"]),
            str(x["scores"]["accessibility"]),
            str(x["scores"]["best-practices"]),
            str(x["scores"]["seo"]),
            f"{x['lcp_ms'] / 1000:.1f} s",
            f"{round(x['tbt_ms'])} ms",
            f"{x['cls']:.3f}",
        )
        for x in lh["results"]
    ]
    low = min(min(x["scores"].values()) for x in lh["results"])
    r.p(
        f"Lighthouse {lh['lighthouse']} was run on every page with its mobile settings and simulated throttling. The "
        f"target was at least 90 in every category; the lowest score on any page and category was {low} (Table "
        f"{r.ref('tab:lh')}). During this work the findings page first scored lower because its content waited for "
        "JavaScript; rendering it on the server fixed this.",
        align="justify",
    )
    check(low >= 90, "Lighthouse target met")
    r.table(
        "tab:lh",
        "Lighthouse scores (mobile)",
        ["Page", "Perf.", "Access.", "Best pr.", "SEO", "LCP", "TBT", "CLS"],
        rows,
        widths=[1.2, 0.7, 0.8, 0.8, 0.6, 0.8, 0.9, 0.7],
    )
    r.h(2, "7.7 Security")
    pa = D.ev("pip_audit.json")
    nr = D.ev("npm_audit_runtime.json")["metadata"]["vulnerabilities"]
    na = D.ev("npm_audit_all.json")["metadata"]["vulnerabilities"]
    py_v = sum(len(x["vulns"]) for x in pa["dependencies"])
    r.p(
        f"pip-audit found {py_v} known vulnerabilities in the {len(pa['dependencies'])} locked Python packages, and "
        f"npm audit found {nr['total']} in the front end's runtime dependencies. Including development tools, npm "
        f"reported {na['total']} advisories of moderate severity, all in a command-line tool that is not shipped with "
        "the application. The code was reviewed against a secure-coding checklist covering uploads, file paths, SQL, "
        "cross-site scripting (including markup in the generated PDF), CSV formula injection, CSRF, error messages, "
        "rate limits and secrets. Both the API and the web pages send a Content Security Policy and other security "
        "headers. The remaining known limits are listed in docs/SECURITY.md.",
        align="justify",
    )
    check(py_v == 0 and nr["total"] == 0, "no runtime vulnerabilities")
    usability(r, D)
    r.h(2, "7.9 Reproducibility")
    r.p(
        "The study can be reproduced from the repository with one command, make study. Seeds depend only on the "
        "dataset, scenario and repeat; a test checks that the same job gives identical results in different "
        "processes. Every number in this report is inserted by the build script from the study output, and every "
        "reference was checked against its DOI record before the report was built.",
        align="justify",
    )


def usability(r: Report, D: Data) -> None:
    """Section 7.8: real SUS results when report/sus.py has scored collected responses, otherwise the plan only."""
    r.h(2, "7.8 Usability")
    s = D.sus
    if not s:
        r.p(
            "The proposal planned a small usability test with the System Usability Scale (SUS) "
            f"{r.c('brooke1996')}. The test materials are ready (Appendix D): a consent statement, five tasks that "
            "cover the whole workflow, the ten SUS statements and a scoring script. The test had not been run when "
            "this report was built, so no SUS score is reported. When responses are added, this section reports "
            f"them automatically, placed on the curved grading scale described by {r.c('lewis2018', narrative=True)}.",
            align="justify",
        )
        return
    names = {
        "t1": "Find the most stable configuration",
        "t2": "Upload a CSV and set the target",
        "t3": "Add a 20% missing scenario",
        "t4": "Choose two models and start a run",
        "t5": "Download the PDF report",
    }
    r.p(
        f"{s['n']} participant{'s' if s['n'] != 1 else ''} completed five tasks and the ten-item SUS questionnaire "
        f"{r.c('brooke1996')} (protocol in Appendix D). The mean SUS score was {f1(s['mean'])} (SD {f1(s['sd'])}, "
        f"median {f1(s['median'])}"
        + (f", 95% CI {f1(s['ci_lo'])} to {f1(s['ci_hi'])}" if s["n"] > 1 else "")
        + f"), grade {s['grade']} on the curved grading scale summarised by {r.c('lewis2018', narrative=True)}, on "
        "which a score of about 68 is average. Table "
        f"{r.ref('tab:sus')} gives the share of participants who finished each task without help.",
        align="justify",
    )
    r.table(
        "tab:sus",
        "Task completion in the usability test",
        ["Task", "Completed without help"],
        [(names[t], pct(v * 100, 0)) for t, v in s["task_completion"].items()],
        widths=[4.7, 2.0],
    )
    if s["comments"]:
        r.p(
            "Comments from participants included: " + "; ".join(f"“{c}”" for c in s["comments"][:6]) + ".",
            align="justify",
        )


# ---------------------------------------------------------------- chapters 8–9


def chapter8(r: Report, D: Data) -> None:
    r.h(1, "8 Limitations")
    r.bullets(
        [
            [
                ("b", "Datasets. "),
                "Results come from three small-to-medium tabular binary classification datasets and may "
                "not hold for large, high-dimensional or non-tabular data.",
            ],
            [
                ("b", "Simulated damage. "),
                "Missingness and noise were simulated (MCAR, one MAR setting, Gaussian noise). Real "
                "degradation, including data missing not at random and label noise, may behave differently.",
            ],
            [
                ("b", "Stability is not correctness. "),
                "A stable explanation can still be unfaithful to the model or to "
                "reality. Faithfulness was not measured.",
            ],
            [
                ("b", "Correlated test blocks. "),
                "The Friedman and Wilcoxon tests treat the 33 dataset × scenario blocks as independent, but the levels "
                "of one type of damage share a dataset, so the p-values are optimistic. The ranking was therefore also "
                "checked within each dataset (Section 5.2), where it held.",
            ],
            [
                ("b", "Mild degradation range. "),
                "In the pre-registered study, missingness went up to 30% and noise up to 20% of a feature's standard "
                "deviation; in this range F1 barely moved, which makes the stability-to-F1 loss ratio large. "
                + (
                    "The extension study (Section 5.7) went up to 50% damage on four datasets, but it was not "
                    "pre-registered and still uses simulated MCAR damage."
                    if D.ext
                    else "Heavier damage may change the balance."
                ),
            ],
            [
                ("b", "Ties in sparse explanations. "),
                "A shallow tree gives zero importance to most features, and Spearman's ρ is sensitive to how those ties "
                "fall. The Decision Tree was also last on cosine similarity, so its position does not depend on this, "
                "but the size of its gap does.",
            ],
            [
                ("b", "Model and explanation are tied. "),
                "Each built-in explanation comes with its own model, so a difference between families is also a "
                "difference between models. Permutation importance was used to separate the two (Section 5.5).",
            ],
            [
                ("b", "Common scale. "),
                "Converting different explanation types to normalised importance shares involves "
                "design choices that can influence comparisons. Permutation importance was used as a cross-check.",
            ],
            [
                ("b", "Unequal loss scales. "),
                "The H3 comparison sets (1 − ρ) × 100 against a relative F1 drop in percent. "
                "The AUDC values give a scale-free view that points the same way, but the ratio should be read as an order of "
                "magnitude.",
            ],
            [
                ("b", "Tuning. "),
                "Hyperparameters were tuned on the first repeat's training split, which overlaps with test "
                "rows of other repeats. This gives a mild optimistic bias to performance in repeats 2 to 10; because the "
                "settings were frozen across scenarios, the stability comparisons are not affected.",
            ],
            [
                ("b", "Fuzzy classifier. "),
                "The fuzzy rule-based classifier promised subject to feasibility was dropped. The "
                "library worked, but its AGPL-3.0 licence is incompatible with releasing the system under the MIT licence.",
            ],
            *(
                []
                if D.sus and D.sus["n"] >= 5
                else [
                    [
                        ("b", "Usability study. "),
                        "The planned SUS test was not carried out."
                        if not D.sus
                        else f"The SUS test had only {D.sus['n']} participants, fewer than the five planned.",
                    ]
                ]
            ),
            *(
                [
                    [
                        ("b", "Small usability sample. "),
                        f"The SUS test had {D.sus['n']} participants, so its confidence interval is wide and the "
                        "result is indicative rather than precise.",
                    ]
                ]
                if D.sus and D.sus["n"] >= 5
                else []
            ),
            [
                ("b", "Design prototypes. "),
                "The proposal planned Figma wireframes. They were replaced by wireframes built "
                "in code and reviewed as screenshots, because the design was iterated directly in the browser.",
            ],
            [
                ("b", "Deployment. "),
                "The system runs locally or with docker compose. A public deployment was out of scope; "
                "it would need HTTPS, stricter rate limiting behind a proxy and a hidden run history.",
            ],
        ]
    )


def chapter9(r: Report, D: Data) -> None:
    S = D.S
    rk = S["rq2"]["ranking"]
    h = {x["id"]: x["verdict"] for x in S["hypotheses"]}
    r.h(1, "9 Conclusion and Future Work")
    r.h(2, "9.1 Conclusion")
    r.p(
        "This study asked whether interpretable-by-design models give more stable explanations than black boxes "
        "explained by SHAP and LIME when the training data are incomplete or noisy. Across "
        f"{S['meta']['n_jobs']} training runs, the answer depends on how a model is paired with its explainer rather "
        "than on the family of explanation. "
        f"{rk[0]['cfg']} was the most stable configuration and gave the best accuracy–stability trade-off in most "
        "scenarios with missing values; regularised Logistic Regression was the best choice under noise; EBM was in "
        "the middle; XGBoost explanations were unstable whichever explainer was used; and the importance of a shallow "
        "decision tree was the least reliable of all. Explained in the same way, by permutation importance, Logistic "
        "Regression was the most stable model, so the Random Forest's lead belongs to the forest together with its "
        "explainer.",
        align="justify",
    )
    r.p(
        f"Explanations changed far more than predictions: stability fell faster than F1 for every configuration, by a "
        f"median factor of {f1(S['rq3']['median_loss_ratio'])}, and many unchanged predictions came with a different "
        f"local explanation. H1 was {h['H1']}, H2 {h['H2']} and H3 {h['H3']}. The practical lesson is that explanation "
        "stability should be tested alongside accuracy whenever a model's data can change. XAI Stability Studio makes "
        "that test available without code.",
        align="justify",
    )
    r.p(f"Table {r.ref('tab:obj')} checks each objective from Section 1.3 against what was delivered.", align="justify")
    r.table(
        "tab:obj",
        "Objectives and how they were met",
        ["Objective", "Status", "Evidence"],
        [
            (
                "1. Implement interpretable and black-box models",
                "Met, without the fuzzy classifier",
                "Five models, seven configurations (Section 3.5); fuzzy model dropped for licensing (Chapter 8)",
            ),
            (
                "2. Clean-data baselines",
                "Met",
                "Baseline F1, balanced accuracy and ROC-AUC (Table "
                f"{r.ref('tab:f1')}); refit and LIME floors (Section 5.3)",
            ),
            (
                "3. Progressive missingness, noise and both",
                "Met",
                f"Twelve scenarios including MAR and KNN checks (Table {r.ref('tab:scen')})",
            ),
            ("4. Measure change in performance and explanations", "Met", "Sections 5.1 to 5.3"),
            (
                "5. Compare stability with several measures",
                "Met",
                "Spearman, top-5 Jaccard, cosine, Kendall's W, local "
                "Jaccard and decoupling, with noise floors (Sections 5.2, 5.3)",
            ),
            ("6. Best trade-off per condition", "Met", f"Frontier and Pareto sets (Table {r.ref('tab:best')})"),
            (
                "7. Build XAI Stability Studio",
                "Met" if D.sus else "Met, without the usability study",
                f"Chapter 4; tested in Chapter 7; SUS mean {f1(D.sus['mean'])} from {D.sus['n']} participants (Section 7.8)"
                if D.sus
                else "Chapter 4; tested in Chapter 7; SUS not yet run (Section 7.8)",
            ),
        ],
        widths=[2.2, 1.6, 2.9],
        align_right_from=None,
        size=9,
    )
    r.h(2, "9.2 Future work")
    r.bullets(
        [
            "Repeat the usability test with more and more varied users, and refine the interface from what they find."
            if D.sus
            else "Run the planned SUS usability study with student volunteers and refine the interface from the results.",
            "Add a fuzzy rule-based classifier under a licence compatible with open release, or release that part "
            "separately.",
            "Extend the degradation to data missing not at random, label noise and distribution shift between training "
            "and use.",
            "Measure faithfulness alongside stability, so that a stable but wrong explanation can be told apart from a "
            "stable and correct one.",
            "Test larger and higher-dimensional datasets, and other explainers such as KernelSHAP and deterministic LIME.",
            "Deploy the system publicly with HTTPS, accounts or per-user history, and stricter abuse limits.",
        ]
    )
