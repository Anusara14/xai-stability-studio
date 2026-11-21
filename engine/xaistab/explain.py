"""Explanations on a common scale (proposal §16 'Common measurement scale'; master prompt §2.4).

Every explanation becomes a non-negative vector over the ORIGINAL features that sums to 1;
one-hot columns are summed back via `groups` (preprocess.feature_groups)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap
from lime.lime_tabular import LimeTabularExplainer
from sklearn.compose import ColumnTransformer
from sklearn.inspection import permutation_importance
from sklearn.pipeline import Pipeline


def to_feature_space(values: np.ndarray, groups: np.ndarray, n_features: int) -> np.ndarray:
    """|values| summed per original feature, then normalised to sum to 1 (row-wise for 2-D).
    An all-zero row stays all-zero rather than becoming NaN."""
    v = np.abs(np.atleast_2d(np.asarray(values, dtype=float)))
    out = np.zeros((v.shape[0], n_features))
    np.add.at(out.T, groups, v.T)
    s = out.sum(axis=1, keepdims=True)
    out = np.divide(out, s, out=np.zeros_like(out), where=s > 0)
    return out[0] if np.ndim(values) == 1 else out


def positive_class_shap(sv: Any) -> np.ndarray:
    """TreeSHAP returns a list (old RF), a 3-D array (n, p, classes) (new RF) or 2-D (XGB)."""
    if isinstance(sv, list):
        return np.asarray(sv[1])
    arr = np.asarray(sv)
    return arr[..., 1] if arr.ndim == 3 else arr


def builtin(name: str, est: Any, B_local: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
    """Raw (transformed-space) global and local built-in explanations."""
    if name == "LR":
        coef = est.coef_[0]
        return coef, B_local * coef  # |standardised coef|; local = coef × x
    if name == "DT":
        return est.feature_importances_, None  # global only
    if name == "EBM":
        return _ebm(est, B_local)
    raise KeyError(name)


def _ebm(est: Any, B_local: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Main-effects EBM: one term per input column. Map terms -> columns via term_features_
    (never by display name), so dropped or reordered terms cannot misalign."""
    n_cols = B_local.shape[1]
    glob = np.zeros(n_cols)
    loc = np.zeros((B_local.shape[0], n_cols))
    imp = est.term_importances()
    contrib = est.eval_terms(B_local)
    for t, feats in enumerate(est.term_features_):
        if len(feats) != 1:
            raise ValueError("EBM must be main-effects only (interactions=0)")
        glob[feats[0]] += imp[t]
        loc[:, feats[0]] += contrib[:, t]
    return glob, loc


def tree_shap(est: Any, B: np.ndarray, local_idx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    sv = positive_class_shap(shap.TreeExplainer(est).shap_values(B))
    return np.abs(sv).mean(axis=0), sv[local_idx]


def lime_local(est: Any, A: np.ndarray, B_local: np.ndarray, seed: int, num_samples: int) -> np.ndarray:
    """LIME weights for each local instance (continuous, no discretisation)."""
    explainer = LimeTabularExplainer(
        A,
        mode="classification",
        discretize_continuous=False,
        random_state=seed,
        feature_names=[f"f{i}" for i in range(A.shape[1])],
        class_names=["0", "1"],
    )
    W = np.zeros_like(B_local, dtype=float)
    for i, row in enumerate(B_local):
        e = explainer.explain_instance(
            row, est.predict_proba, num_features=A.shape[1], num_samples=num_samples, labels=(1,)
        )
        for fi, wt in e.as_map()[1]:
            W[i, fi] = wt
    return W


def permutation(
    pre: ColumnTransformer, est: Any, Xte: pd.DataFrame, yte: np.ndarray, repeats: int, seed: int
) -> np.ndarray:
    """Permutation importance on the clean test set, permuting ORIGINAL columns through the
    fitted pipeline (so one-hot groups move together). Negative means clip to 0."""
    pipe = Pipeline([("pre", pre), ("model", est)])
    r = permutation_importance(pipe, Xte, yte, scoring="roc_auc", n_repeats=repeats, random_state=seed, n_jobs=1)
    v = np.clip(r.importances_mean, 0.0, None)
    s = v.sum()
    return v / s if s > 0 else v
