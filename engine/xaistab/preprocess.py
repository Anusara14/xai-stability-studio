"""Leak-free preprocessing (proposal §13): fitted on (degraded) training data only."""

from __future__ import annotations

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.impute import KNNImputer, SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .data import Dataset


def build_preprocessor(ds: Dataset, imputer: str = "median") -> ColumnTransformer:
    """Numeric: impute (median or KNN k=5) then standardise. Categorical: most-frequent then
    one-hot. Column order in the output: all numeric, then each categorical's dummies."""
    num_imp = (
        KNNImputer(n_neighbors=5, keep_empty_features=True)
        if imputer == "knn"
        else SimpleImputer(strategy="median", keep_empty_features=True)
    )
    parts: list[tuple[str, Pipeline, list[str]]] = [
        ("num", Pipeline([("imp", num_imp), ("sc", StandardScaler())]), ds.numeric)
    ]
    if ds.categorical:
        cat = Pipeline(
            [
                ("imp", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
                ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
            ]
        )
        parts.append(("cat", cat, list(ds.categorical)))
    return ColumnTransformer(parts, remainder="drop", verbose_feature_names_out=False)


def feature_groups(pre: ColumnTransformer, features: list[str]) -> np.ndarray:
    """For a fitted preprocessor, the index (into `features`) of the original feature behind
    each output column. Built from the encoder's own categories, not from name prefixes."""
    groups: list[int] = []
    for name, trans, cols in pre.transformers_:
        if name == "num":
            groups.extend(features.index(c) for c in cols)
        elif name == "cat":
            oh: OneHotEncoder = trans.named_steps["oh"]
            for c, cats in zip(cols, oh.categories_, strict=True):
                groups.extend([features.index(c)] * len(cats))
    return np.asarray(groups, dtype=int)
