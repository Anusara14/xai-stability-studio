"""Performance and stability metrics (proposal §18; master prompt §2.5)."""

from __future__ import annotations

import numpy as np
from scipy.stats import rankdata, spearmanr
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def performance(y: np.ndarray, proba: np.ndarray) -> dict[str, float]:
    yh = (proba >= 0.5).astype(int)
    return {
        "acc": float(accuracy_score(y, yh)),
        "prec": float(precision_score(y, yh, zero_division=0)),
        "rec": float(recall_score(y, yh, zero_division=0)),
        "f1": float(f1_score(y, yh, zero_division=0)),
        "bacc": float(balanced_accuracy_score(y, yh)),
        "auc": float(roc_auc_score(y, proba)),
    }


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    """Rank correlation with average ranks for ties. If either vector is constant (e.g. an
    all-zero DT importance), ρ is undefined: identical vectors score 1, otherwise 0 (PLAN §2.10)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if np.ptp(a) == 0 or np.ptp(b) == 0:
        return 1.0 if np.array_equal(a, b) else 0.0
    return float(spearmanr(a, b).statistic)


def top_k(v: np.ndarray, k: int) -> set[int]:
    """Indices of the k largest values; ties broken by lower index (stable, deterministic)."""
    return set(np.argsort(-np.asarray(v, float), kind="stable")[:k].tolist())


def jaccard_topk(a: np.ndarray, b: np.ndarray, k: int) -> float:
    k = min(k, len(a))
    A, B = top_k(a, k), top_k(b, k)
    return len(A & B) / len(A | B)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if na == 0 or nb == 0:
        return 1.0 if na == nb else 0.0
    return float(np.clip(np.dot(a, b) / (na * nb), -1.0, 1.0))


def kendall_w(M: np.ndarray) -> float:
    """Kendall's W for m raters (rows) ranking n items (columns), with tie correction.
    Higher importance = rank 1. Returns a value in [0, 1]."""
    M = np.asarray(M, float)
    m, n = M.shape
    if m < 2 or n < 2:
        return float("nan")
    R = np.vstack([rankdata(-row, method="average") for row in M])
    S = float(((R.sum(axis=0) - m * (n + 1) / 2) ** 2).sum())
    T = 0.0
    for row in R:
        _, counts = np.unique(row, return_counts=True)
        T += float((counts**3 - counts).sum())
    denom = m**2 * (n**3 - n) - m * T
    return float(np.clip(12 * S / denom, 0.0, 1.0)) if denom > 0 else float("nan")  # all tied: undefined


def local_jaccard(L0: np.ndarray, L1: np.ndarray, k: int = 3) -> np.ndarray:
    return np.array([jaccard_topk(a, b, k) for a, b in zip(L0, L1, strict=True)])


def explanation_changed(L0: np.ndarray, L1: np.ndarray, threshold: float | None, k: int = 3) -> np.ndarray:
    """Per instance: did the local explanation change? threshold=None means the pilot rule
    (any top-k change); otherwise top-1 changed OR top-k Jaccard < threshold."""
    jac = local_jaccard(L0, L1, k)
    if threshold is None:
        return jac < 1.0
    top1 = np.argmax(L0, axis=1) != np.argmax(L1, axis=1)
    return top1 | (jac < threshold)


def decoupling_rate(
    pred0: np.ndarray,
    pred1: np.ndarray,
    L0: np.ndarray,
    L1: np.ndarray,
    threshold: float | None = 0.5,
) -> float:
    """% of instances whose prediction is unchanged but whose explanation changed (RQ3)."""
    same = np.asarray(pred0) == np.asarray(pred1)
    return float(np.mean(same & explanation_changed(L0, L1, threshold)) * 100)


def audc(levels: list[float], values: list[float], start: float = 1.0) -> float:
    """Area under a stability-vs-degradation curve, trapezoid rule, normalised to [0, 1] by the
    level range. The curve starts at level 0 with `start` (1.0 = identical to baseline)."""
    xs = np.array([0.0, *levels])
    ys = np.array([start, *values])
    order = np.argsort(xs)
    xs, ys = xs[order], ys[order]
    if xs[-1] <= 0:
        raise ValueError("levels must include a positive value")
    return float(np.trapezoid(ys, xs) / xs[-1])
