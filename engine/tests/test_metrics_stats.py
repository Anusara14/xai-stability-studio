from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy.stats import friedmanchisquare, wilcoxon
from statsmodels.stats.multitest import multipletests
from xaistab import metrics as M
from xaistab import stats as St

RNG = np.random.default_rng(42)


def test_spearman_identities() -> None:
    v = RNG.random(10)
    assert M.spearman(v, v) == pytest.approx(1.0)
    assert M.spearman(v, -v) == pytest.approx(-1.0)
    assert M.spearman(np.zeros(5), np.zeros(5)) == 1.0
    assert M.spearman(np.zeros(5), np.arange(5.0)) == 0.0


def test_jaccard_identities() -> None:
    a, b = np.array([5, 4, 3, 2, 1.0]), np.array([1, 2, 3, 4, 5.0])
    assert M.jaccard_topk(a, a, 3) == 1.0
    assert M.jaccard_topk(a, b, 2) == 0.0
    assert M.jaccard_topk(a, b, 3) == pytest.approx(1 / 5)
    assert M.jaccard_topk(a, b, 99) == 1.0  # k capped at length
    assert M.top_k(np.array([1.0, 1.0, 0.0]), 1) == {0}  # ties -> lower index


def test_cosine_bounded() -> None:
    for _ in range(50):
        a, b = RNG.normal(size=6), RNG.normal(size=6)
        assert -1.0 <= M.cosine(a, b) <= 1.0
    assert M.cosine(np.ones(3), np.ones(3)) == pytest.approx(1.0)
    assert M.cosine(np.zeros(3), np.zeros(3)) == 1.0
    assert M.cosine(np.zeros(3), np.ones(3)) == 0.0


def test_kendall_w() -> None:
    same = np.tile(RNG.random(8), (5, 1))
    assert M.kendall_w(same) == pytest.approx(1.0)
    for _ in range(20):
        w = M.kendall_w(RNG.random((6, 9)))
        assert 0.0 <= w <= 1.0
    assert np.isnan(M.kendall_w(np.ones((1, 4))))
    assert np.isnan(M.kendall_w(np.ones((3, 4))))  # all tied -> undefined
    # textbook: two raters, perfectly reversed, n=3 -> W = 0
    assert M.kendall_w(np.array([[3, 2, 1.0], [1, 2, 3.0]])) == pytest.approx(0.0)


def test_audc() -> None:
    assert M.audc([5, 10, 20, 30], [1, 1, 1, 1]) == pytest.approx(1.0)
    assert M.audc([10], [0.0]) == pytest.approx(0.5)
    assert M.audc([20, 10], [0.5, 1.0]) == M.audc([10, 20], [1.0, 0.5])
    with pytest.raises(ValueError):
        M.audc([0], [1.0])


def test_decoupling_rules() -> None:
    L0 = np.array([[3, 2, 1, 0.0], [3, 2, 1, 0.0], [3, 2, 1, 0.0]])
    L1 = np.array([[3, 2, 1, 0.0], [3, 2, 0, 1.0], [0, 2, 1, 3.0]])  # same, top-3 tweak, top-1 change
    p = np.array([1, 1, 1])
    assert M.decoupling_rate(p, p, L0, L1, None) == pytest.approx(200 / 3)
    assert M.decoupling_rate(p, p, L0, L1, 0.5) == pytest.approx(100 / 3)  # J=0.5 is not < 0.5
    assert M.decoupling_rate(p, np.array([1, 1, 0]), L0, L1, 0.5) == 0.0
    assert M.local_jaccard(L0, L1).tolist() == pytest.approx([1.0, 0.5, 0.5])


def test_performance_metrics() -> None:
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.6, 0.4, 0.9])
    m = M.performance(y, p)
    assert m["acc"] == 0.5 and m["auc"] == 0.75 and m["f1"] == 0.5 and m["bacc"] == 0.5


def test_holm_matches_statsmodels() -> None:
    p = [0.001, 0.04, 0.03, 0.2, 0.0005]
    assert St.holm(p) == pytest.approx(list(multipletests(p, method="holm")[1]))
    assert St.holm([]) == []


def test_friedman_matches_scipy_and_cd() -> None:
    blk = pd.DataFrame(RNG.random((33, 7)), columns=list("ABCDEFG"))
    fr = St.friedman(blk)
    ref = friedmanchisquare(*[blk[c] for c in blk])
    assert fr is not None
    assert fr["chi2"] == pytest.approx(ref.statistic) and fr["p"] == pytest.approx(ref.pvalue)
    # Demšar (2006) Table 5: q_0.05 for k=7 is 2.949
    assert fr["critical_difference"] == pytest.approx(2.949 * np.sqrt(7 * 8 / (6 * 33)), rel=1e-3)
    assert sum(fr["mean_ranks"].values()) == pytest.approx(7 * 8 / 2)
    assert St.friedman(blk.iloc[:1]) is None and St.friedman(blk.iloc[:, :2]) is None


def test_wilcoxon_matches_scipy_and_effect_size() -> None:
    x, y = RNG.random(20), RNG.random(20)
    t = St.wilcoxon_test(x, y)
    ref = wilcoxon(x, y)
    assert t is not None and t["p"] == pytest.approx(ref.pvalue) and t["W"] == pytest.approx(ref.statistic)
    assert St.rank_biserial(x + 1, x) == 1.0 and St.rank_biserial(x, x + 1) == -1.0
    assert St.rank_biserial(x, x) == 0.0
    assert St.wilcoxon_test(x, x) is None
    assert St.wilcoxon_test(np.array([1.0, np.nan]), np.array([0.0, 1.0])) is None


def test_pairwise_and_bootstrap() -> None:
    blk = pd.DataFrame({"A": RNG.random(30) + 0.3, "B": RNG.random(30), "C": RNG.random(30)})
    W = St.pairwise_wilcoxon(blk, [("A", "B"), ("B", "C"), ("A", "Z")])
    assert list(W.A) == ["A", "B"] and W.p_holm.ge(W.p).all() and W.significant.iloc[0]
    assert St.pairwise_wilcoxon(blk, [("A", "Z")]).empty
    lo, hi = St.bootstrap_ci(blk.A.to_numpy())
    assert lo < blk.A.mean() < hi
    assert St.bootstrap_ci(blk.A.to_numpy()) == (lo, hi)  # seeded
    assert all(np.isnan(St.bootstrap_ci(np.array([np.nan]))))
