"""Model factory (proposal §15 class imbalance, §16 models; master prompt §2.4)."""

from __future__ import annotations

from typing import Any

import numpy as np
from interpret.glassbox import ExplainableBoostingClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

# Fixed settings; tuned values (tuning.GRIDS) are merged on top.
DEFAULTS: dict[str, dict[str, Any]] = {
    "LR": {"C": 1.0, "max_iter": 5000, "class_weight": "balanced"},  # L2 is the default penalty
    "DT": {"max_depth": 4, "class_weight": "balanced"},
    "EBM": {"interactions": 0, "outer_bags": 8, "n_jobs": 1},
    "RF": {"n_estimators": 300, "class_weight": "balanced", "n_jobs": 1},
    "XGB": {
        "n_estimators": 200,
        "max_depth": 4,
        "learning_rate": 0.05,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
        "tree_method": "hist",
        "eval_metric": "logloss",
        "n_jobs": 1,
    },
}


def pos_weight(y: np.ndarray) -> float:
    """XGBoost scale_pos_weight = negatives / positives."""
    pos = int(y.sum())
    return float((len(y) - pos) / pos) if pos else 1.0


def make_model(name: str, params: dict[str, Any] | None, seed: int, y: np.ndarray) -> Any:
    p = {**DEFAULTS[name], **(params or {})}
    if name == "LR":
        return LogisticRegression(**p)
    if name == "DT":
        if p.get("max_depth") is None or p["max_depth"] > 4:
            raise ValueError("DT max_depth must be <= 4 (proposal Table 5)")
        return DecisionTreeClassifier(random_state=seed, **p)
    if name == "EBM":
        return ExplainableBoostingClassifier(random_state=seed, **p)
    if name == "RF":
        return RandomForestClassifier(random_state=seed, **p)
    if name == "XGB":
        return XGBClassifier(random_state=seed, scale_pos_weight=pos_weight(y), **p)
    raise KeyError(name)


def fit_kwargs(name: str, y: np.ndarray) -> dict[str, Any]:
    """EBM has no class_weight, so it gets balanced sample weights instead (proposal §15)."""
    return {"sample_weight": compute_sample_weight("balanced", y)} if name == "EBM" else {}


def fit(name: str, est: Any, X: np.ndarray, y: np.ndarray) -> Any:
    return est.fit(X, y, **fit_kwargs(name, y))
