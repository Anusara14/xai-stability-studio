from __future__ import annotations

from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd
import pytest
from xaistab import experiment, preprocess
from xaistab.config import Scenario
from xaistab.data import Dataset, load_benchmark, split
from xaistab.degrade import add_noise, choose_mar_driver, degrade, mar_mask, missing_rate
from xaistab.explain import to_feature_space
from xaistab.preprocess import build_preprocessor, feature_groups

from .conftest import small_cfg

RNG = lambda s=0: np.random.default_rng(s)  # noqa: E731


@pytest.mark.parametrize("rate", [0.05, 0.10, 0.20, 0.30])
def test_mcar_rate(raw_dir: Path, rate: float) -> None:
    ds = load_benchmark("breast_cancer", raw_dir)
    Xtr, *_ = split(ds, 0)
    out = degrade(Xtr, Scenario("m", missing=rate), ds.noise_cols, RNG())
    assert abs(missing_rate(out) - rate) < 0.015  # ±1.5 pp


@pytest.mark.parametrize("k", [0.05, 0.10, 0.20])
def test_noise_sd_matches_k_sigma(raw_dir: Path, k: float) -> None:
    ds = load_benchmark("wine_quality", raw_dir)
    X = ds.X
    out = add_noise(X, ds.noise_cols, k, RNG(1))
    ratio = ((out - X).std() / (k * X.std()))[ds.noise_cols]
    assert ratio.between(0.9, 1.1).all()


def test_noise_skips_categorical_and_binary(heart: Dataset) -> None:
    Xtr, *_ = split(heart, 0)
    out = degrade(Xtr, Scenario("n", noise=0.2), heart.noise_cols, RNG())
    for c in (*heart.categorical, *heart.binary):
        assert out[c].equals(Xtr[c])
    assert not out[heart.noise_cols[0]].equals(Xtr[heart.noise_cols[0]])


def test_noise_constant_column_untouched() -> None:
    X = pd.DataFrame({"a": [1.0] * 5, "b": np.arange(5.0)})
    out = add_noise(X, ["a", "b"], 0.5, RNG())
    assert (out.a == 1.0).all() and not out.b.equals(X.b)


@pytest.mark.parametrize("name", ["breast_cancer", "heart_disease", "wine_quality"])
def test_mar_rate_and_groups(raw_dir: Path, name: str) -> None:
    ds = load_benchmark(name, raw_dir)
    Xtr, _, ytr, _ = split(ds, 0)
    driver = choose_mar_driver(Xtr, ytr, ds.noise_cols)
    out = degrade(Xtr, Scenario("mar", missing=0.2, mechanism="MAR"), ds.noise_cols, RNG(), driver)
    assert abs(missing_rate(out) - 0.2) < 0.015
    assert not out[driver].isna().any()
    hi = Xtr[driver] > Xtr[driver].median()
    others = out.drop(columns=driver).isna()
    r_hi, r_lo = others[hi.to_numpy()].to_numpy().mean(), others[~hi.to_numpy()].to_numpy().mean()
    assert r_hi / r_lo == pytest.approx(3.0, rel=0.2)  # 1.5p vs 0.5p


def test_mar_driver_rule_and_errors() -> None:
    X = pd.DataFrame(
        {
            "noise": RNG().normal(size=100),
            "signal": np.r_[np.zeros(50), np.ones(50)] + RNG(1).normal(0, 0.1, 100),
            "const": 1.0,
        }
    )
    y = np.r_[np.zeros(50), np.ones(50)].astype(int)
    assert choose_mar_driver(X, y, ["noise", "signal", "const"]) == "signal"
    with pytest.raises(ValueError):
        choose_mar_driver(X, y, [])
    with pytest.raises(ValueError):
        degrade(X, Scenario("m", missing=0.2, mechanism="MAR"), [], RNG())
    with pytest.raises(ValueError):
        mar_mask(X[["noise"]], "noise", 0.2, RNG())


def test_degrade_does_not_mutate_input(heart: Dataset) -> None:
    Xtr, *_ = split(heart, 0)
    before = Xtr.copy()
    degrade(Xtr, Scenario("c", missing=0.2, noise=0.2), heart.noise_cols, RNG())
    pd.testing.assert_frame_equal(Xtr, before)
    assert degrade(Xtr, Scenario("S0_baseline"), heart.noise_cols, RNG()).equals(Xtr)


def test_feature_groups_sum_back(mixed: Dataset) -> None:
    pre = build_preprocessor(mixed).fit(mixed.X)
    g = feature_groups(pre, mixed.features)
    names = list(pre.get_feature_names_out())
    assert len(g) == len(names) == 3 + 3  # cp_x, age, sex + 3 dummies of cp
    assert [mixed.features[i] for i in g] == ["cp_x", "age", "sex", "cp", "cp", "cp"]
    vec = np.array([0.1, 0.2, 0.3, 0.1, 0.1, 0.2])
    assert to_feature_space(vec, g, 4) == pytest.approx([0.4, 0.1, 0.2, 0.3])


def test_knn_preprocessor_imputes(mixed: Dataset) -> None:
    X = mixed.X.copy()
    X.loc[:20, "age"] = np.nan
    X.loc[:10, "cp"] = np.nan
    out = build_preprocessor(mixed, "knn").fit_transform(X)
    assert not np.isnan(out).any()
    assert type(build_preprocessor(mixed, "knn").transformers[0][1].named_steps["imp"]).__name__ == "KNNImputer"


def test_no_leakage_preprocessor_fit_on_train_only(iris: Dataset, tmp_path: Path) -> None:
    """Spy on ColumnTransformer.fit: it must be called exactly once per job, with the degraded
    TRAINING rows only (never a test row)."""
    cfg = small_cfg(tmp_path, refit_floor=False)
    seen: list[pd.DataFrame] = []
    real = preprocess.build_preprocessor

    def spy_build(ds: Dataset, imputer: str = "median"):  # type: ignore[no-untyped-def]
        ct = real(ds, imputer)
        orig = ct.fit

        def fit(X, y=None):  # type: ignore[no-untyped-def]
            seen.append(X.copy())
            return orig(X, y)

        ct.fit = fit  # type: ignore[method-assign]
        return ct

    _, Xte, *_ = split(iris, 0)
    with mock.patch.object(experiment, "build_preprocessor", spy_build):
        experiment.run_job(iris, 3, cfg.scenarios[1], 1, 0, cfg)
    assert len(seen) == 1
    fitted = seen[0]
    assert len(fitted) == len(iris.X) - len(Xte)
    assert fitted.isna().any().any()  # it saw the degraded table
    test_rows = {tuple(r) for r in Xte.round(6).to_numpy()}
    train_rows = {tuple(r) for r in split(iris, 0)[0].round(6).to_numpy()}
    assert not (test_rows - train_rows) & {tuple(r) for r in fitted.fillna(-999).round(6).to_numpy()}


def test_test_set_never_modified(iris: Dataset, tmp_path: Path) -> None:
    cfg = small_cfg(tmp_path)
    before = iris.X.copy()
    _, Xte_before, _, yte_before = split(iris, 0)
    with mock.patch.object(experiment, "degrade", wraps=experiment.degrade) as spy:
        experiment.run_job(iris, 3, cfg.scenarios[1], 1, 0, cfg)
    assert spy.call_count == 1 and len(spy.call_args.args[0]) == len(iris.X) - len(Xte_before)
    pd.testing.assert_frame_equal(iris.X, before)
    _, Xte_after, _, yte_after = split(iris, 0)
    pd.testing.assert_frame_equal(Xte_before, Xte_after)
    assert (yte_before == yte_after).all()
