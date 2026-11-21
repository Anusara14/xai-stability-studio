from __future__ import annotations

import numpy as np
import pytest
from xaistab import explain, models
from xaistab.data import Dataset, split
from xaistab.preprocess import build_preprocessor, feature_groups
from xaistab.tuning import GRIDS, tune_model


@pytest.fixture(scope="module")
def fitted(request: pytest.FixtureRequest) -> dict:
    from xaistab.data import load_benchmark

    from .conftest import RAW

    ds = load_benchmark("heart_disease", RAW)
    Xtr, Xte, ytr, yte = split(ds, 0)
    pre = build_preprocessor(ds).fit(Xtr)
    A, B = pre.transform(Xtr), pre.transform(Xte)
    est = {m: models.fit(m, models.make_model(m, None, 0, ytr), A, ytr) for m in models.DEFAULTS}
    return {
        "ds": ds,
        "pre": pre,
        "A": A,
        "B": B,
        "Xte": Xte,
        "yte": yte,
        "ytr": ytr,
        "est": est,
        "groups": feature_groups(pre, ds.features),
    }


def test_to_feature_space() -> None:
    g = np.array([0, 1, 1, 2])
    v = to = explain.to_feature_space(np.array([-1.0, 1.0, 2.0, 0.0]), g, 3)
    assert to.sum() == pytest.approx(1) and v[1] == pytest.approx(0.75)
    M = explain.to_feature_space(np.array([[1, 0, 0, 0.0], [0, 0, 0, 0.0]]), g, 3)
    assert M[0].tolist() == [1, 0, 0] and M[1].tolist() == [0, 0, 0]


def test_positive_class_shap_shapes() -> None:
    a = np.arange(12.0).reshape(3, 2, 2)
    assert explain.positive_class_shap(a).tolist() == a[..., 1].tolist()
    assert explain.positive_class_shap([np.zeros((3, 2)), np.ones((3, 2))]).sum() == 6
    assert explain.positive_class_shap(np.ones((3, 2))).shape == (3, 2)


def test_model_factory() -> None:
    y = np.array([0, 0, 0, 1])
    assert models.pos_weight(y) == 3.0 and models.pos_weight(np.zeros(3)) == 1.0
    assert models.make_model("XGB", None, 0, y).get_params()["scale_pos_weight"] == 3.0
    assert models.make_model("RF", {"max_depth": 6}, 1, y).max_depth == 6
    with pytest.raises(ValueError):
        models.make_model("DT", {"max_depth": 8}, 0, y)
    with pytest.raises(KeyError):
        models.make_model("SVM", None, 0, y)
    assert "sample_weight" in models.fit_kwargs("EBM", y) and models.fit_kwargs("LR", y) == {}
    assert all(v["max_depth"] <= 4 for v in [{"max_depth": d} for d in GRIDS["DT"]["max_depth"]])


def test_builtin_explanations(fitted: dict) -> None:
    B = fitted["B"][:5]
    g, lo = explain.builtin("LR", fitted["est"]["LR"], B)
    assert lo is not None and lo.shape == B.shape and np.allclose(lo, B * g)
    g, lo = explain.builtin("DT", fitted["est"]["DT"], B)
    assert lo is None and g.sum() == pytest.approx(1)
    g, lo = explain.builtin("EBM", fitted["est"]["EBM"], B)
    assert g.shape == (B.shape[1],) and (g >= 0).all() and lo.shape == B.shape
    with pytest.raises(KeyError):
        explain.builtin("RF", fitted["est"]["RF"], B)


def test_ebm_terms_map_by_index(fitted: dict) -> None:
    ebm = fitted["est"]["EBM"]
    assert all(len(f) == 1 for f in ebm.term_features_)
    g, _ = explain.builtin("EBM", ebm, fitted["B"][:2])
    assert g[ebm.term_features_[0][0]] == pytest.approx(ebm.term_importances()[0])


def test_ebm_rejects_interactions(fitted: dict) -> None:
    class Fake:
        term_features_ = [(0,), (0, 1)]

        def term_importances(self) -> list[float]:
            return [1.0, 1.0]

        def eval_terms(self, X: np.ndarray) -> np.ndarray:
            return np.zeros((len(X), 2))

    with pytest.raises(ValueError):
        explain.builtin("EBM", Fake(), fitted["B"][:2])


@pytest.mark.parametrize("m", ["RF", "XGB"])
def test_tree_shap_and_lime(fitted: dict, m: str) -> None:
    li = np.array([0, 3, 5])
    g, lo = explain.tree_shap(fitted["est"][m], fitted["B"], li)
    assert g.shape == (fitted["B"].shape[1],) and lo.shape == (3, fitted["B"].shape[1])
    W1 = explain.lime_local(fitted["est"][m], fitted["A"], fitted["B"][li], 1, 200)
    W2 = explain.lime_local(fitted["est"][m], fitted["A"], fitted["B"][li], 1, 200)
    assert W1.shape == (3, fitted["B"].shape[1]) and np.allclose(W1, W2)  # seeded


def test_permutation_importance(fitted: dict) -> None:
    v = explain.permutation(fitted["pre"], fitted["est"]["LR"], fitted["Xte"], fitted["yte"], 3, 0)
    assert len(v) == len(fitted["ds"].features) and (v >= 0).all() and v.sum() == pytest.approx(1)


def test_tuning_stays_in_grid(iris: Dataset) -> None:
    out = tune_model(iris, "LR", folds=3, n_jobs=1)
    assert out["params"]["C"] in GRIDS["LR"]["C"] and 0 <= out["cv_f1"] <= 1
