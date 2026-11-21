"""Hyperparameter tuning once per dataset × model on clean data (proposal §16, PLAN §2.5).

Tuning uses only the clean training split of repeat 0 (stratified 5-fold CV, F1), so no
test fold is ever seen. The chosen values are frozen for every repeat and scenario."""

from __future__ import annotations

from typing import Any

from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline

from . import models
from .data import Dataset, split
from .preprocess import build_preprocessor

GRIDS: dict[str, dict[str, list[Any]]] = {
    "LR": {"C": [0.01, 0.1, 1.0, 10.0]},
    "DT": {"max_depth": [2, 3, 4], "min_samples_leaf": [1, 5, 10]},
    "EBM": {"learning_rate": [0.01, 0.04], "max_leaves": [2, 3]},
    "RF": {"max_depth": [None, 6], "min_samples_leaf": [1, 3], "max_features": ["sqrt", 0.5]},
    "XGB": {"n_estimators": [100, 300], "max_depth": [2, 4], "learning_rate": [0.05, 0.1]},
}


def tune_model(ds: Dataset, name: str, folds: int = 5, n_jobs: int = -1, test_size: float = 0.30) -> dict[str, Any]:
    Xtr, _, ytr, _ = split(ds, repeat=0, test_size=test_size)
    pipe = Pipeline(
        [
            ("pre", build_preprocessor(ds)),
            ("model", models.make_model(name, None, seed=0, y=ytr)),
        ]
    )
    grid = {f"model__{k}": v for k, v in GRIDS[name].items()}
    search = GridSearchCV(
        pipe,
        grid,
        scoring="f1",
        n_jobs=n_jobs,
        refit=False,
        cv=StratifiedKFold(folds, shuffle=True, random_state=0),
    )
    fit_params = {f"model__{k}": v for k, v in models.fit_kwargs(name, ytr).items()}
    search.fit(Xtr, ytr, **fit_params)
    best = {k.removeprefix("model__"): v for k, v in search.best_params_.items()}
    return {"params": best, "cv_f1": float(search.best_score_)}


def tune_dataset(
    ds: Dataset, model_names: tuple[str, ...], folds: int = 5, n_jobs: int = -1, test_size: float = 0.30
) -> dict[str, dict[str, Any]]:
    return {m: tune_model(ds, m, folds, n_jobs, test_size) for m in model_names}
