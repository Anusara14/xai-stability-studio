"""Statistical tests (proposal §18 'Statistical testing'; master prompt §2.6; Demšar 2006)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import scikit_posthocs as sp
from scipy.stats import friedmanchisquare, rankdata, studentized_range, wilcoxon
from statsmodels.stats.multitest import multipletests


def friedman(blocks: pd.DataFrame, higher_is_better: bool = True) -> dict[str, Any] | None:
    """Rows = blocks, columns = configurations. Returns χ², p, mean ranks (1 = best),
    the Nemenyi p-value matrix and the critical difference at α = 0.05."""
    blocks = blocks.dropna()
    n, k = blocks.shape
    if n < 2 or k < 3:
        return None
    stat = friedmanchisquare(*[blocks[c].to_numpy() for c in blocks.columns])
    ranks = blocks.rank(axis=1, ascending=not higher_is_better).mean()
    nem = sp.posthoc_nemenyi_friedman(blocks.to_numpy())
    nem.index = nem.columns = list(blocks.columns)
    q = float(studentized_range.ppf(0.95, k, np.inf) / np.sqrt(2))
    return {
        "chi2": float(stat.statistic),
        "p": float(stat.pvalue),
        "n_blocks": n,
        "k": k,
        "mean_ranks": {c: float(v) for c, v in ranks.items()},
        "critical_difference": float(q * np.sqrt(k * (k + 1) / (6 * n))),
        "nemenyi_p": nem.astype(float).round(6).to_dict(),
    }


def rank_biserial(x: np.ndarray, y: np.ndarray) -> float:
    """Matched-pairs rank-biserial r = (R+ − R−) / (R+ + R−); zero differences dropped.
    Positive means x tends to be larger than y."""
    d = np.asarray(x, float) - np.asarray(y, float)
    d = d[d != 0]
    if len(d) == 0:
        return 0.0
    r = rankdata(np.abs(d))
    pos, neg = r[d > 0].sum(), r[d < 0].sum()
    return float((pos - neg) / (pos + neg))


def bootstrap_ci(x: np.ndarray, n_boot: int = 5000, seed: int = 0, alpha: float = 0.05) -> tuple[float, float]:
    """Percentile bootstrap CI of the mean, seeded so reports are reproducible."""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    means = rng.choice(x, size=(n_boot, len(x)), replace=True).mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return (float(lo), float(hi))


def wilcoxon_test(x: np.ndarray, y: np.ndarray, alternative: str = "two-sided") -> dict[str, float] | None:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    if len(x) < 2 or np.all(x == y):
        return None
    res = wilcoxon(x, y, alternative=alternative, zero_method="wilcox")
    return {
        "n": int(len(x)),
        "W": float(res.statistic),
        "p": float(res.pvalue),
        "r_rb": rank_biserial(x, y),
        "mean_a": float(x.mean()),
        "mean_b": float(y.mean()),
        "mean_diff": float((x - y).mean()),
    }


def holm(pvals: list[float]) -> list[float]:
    if not pvals:
        return []
    return [float(v) for v in multipletests(pvals, alpha=0.05, method="holm")[1]]


def pairwise_wilcoxon(
    blocks: pd.DataFrame, pairs: list[tuple[str, str]], alternative: str = "two-sided"
) -> pd.DataFrame:
    """Planned comparisons with Holm correction across the listed pairs."""
    rows = []
    for a, b in pairs:
        if a not in blocks or b not in blocks:
            continue
        t = wilcoxon_test(blocks[a].to_numpy(), blocks[b].to_numpy(), alternative)
        if t is not None:
            rows.append({"A": a, "B": b, **t})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["p_holm"] = holm(df["p"].tolist())
    df["significant"] = df["p_holm"] < 0.05
    return df
