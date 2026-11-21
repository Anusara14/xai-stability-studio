from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from xaistab.config import CONFIGS, DEFAULT_SCENARIOS, Scenario, StudyConfig, load_config, with_overrides
from xaistab.data import BENCHMARKS, Dataset, from_frame, load_benchmark, split

ROOT = Path(__file__).resolve().parents[2]


def test_default_scenarios_match_design() -> None:
    names = [s.name for s in DEFAULT_SCENARIOS]
    assert names[0] == "S0_baseline" and len(names) == 12
    s9 = StudyConfig().scenario("S9_comb20")
    assert (s9.missing, s9.noise) == (0.2, 0.2)
    assert StudyConfig().scenario("S10_MAR20").mechanism == "MAR"
    assert StudyConfig().scenario("S11_miss20_KNN").imputer == "knn"
    assert StudyConfig().scenario_index("S4_miss30") == 4
    with pytest.raises(KeyError):
        StudyConfig().scenario("nope")


@pytest.mark.parametrize(
    "kw",
    [
        {"missing": 1.0},
        {"noise": -0.1},
        {"mechanism": "MNAR"},
        {"imputer": "mice"},
    ],
)
def test_scenario_validation(kw: dict) -> None:
    with pytest.raises(ValueError):
        Scenario("bad", **kw)


@pytest.mark.parametrize(
    "kw",
    [
        {"repeats": 0},
        {"test_size": 0.9},
        {"models": ("LR", "SVM")},
        {"scenarios": (Scenario("S1", missing=0.1),)},
        {"scenarios": (Scenario("S0_baseline"), Scenario("S0_baseline"))},
    ],
)
def test_config_validation(kw: dict) -> None:
    with pytest.raises(ValueError):
        StudyConfig(**kw)


def test_configs_follow_models() -> None:
    assert StudyConfig().configs == CONFIGS
    assert StudyConfig(models=("LR", "RF")).configs == ("LR-coef", "RF-SHAP", "RF-LIME")
    assert with_overrides(StudyConfig(), repeats=3).repeats == 3


def test_load_config(tmp_path: Path) -> None:
    cfg = load_config(ROOT / "study" / "config.yaml")
    assert cfg.repeats == 10 and cfg.n_local == 100 and len(cfg.scenarios) == 12
    tiny = load_config(ROOT / "study" / "tiny.yaml")
    assert [s.name for s in tiny.scenarios] == ["S0_baseline", "S3_miss20", "S7_noise20"]
    bad = tmp_path / "bad.yaml"
    bad.write_text("repeets: 3\n")
    with pytest.raises(ValueError, match="unknown config keys"):
        load_config(bad)
    empty = tmp_path / "empty.yaml"
    empty.write_text("")
    assert load_config(empty) == StudyConfig()


@pytest.mark.parametrize(
    "name,rows,feats,pos",
    [
        ("breast_cancer", 569, 30, (0.36, 0.38)),
        ("heart_disease", 297, 13, (0.44, 0.48)),
        ("wine_quality", 1359, 11, (0.12, 0.15)),
    ],
)
def test_benchmarks(raw_dir: Path, name: str, rows: int, feats: int, pos: tuple[float, float]) -> None:
    ds = load_benchmark(name, raw_dir)
    assert ds.X.shape == (rows, feats)
    assert pos[0] < ds.positive_rate < pos[1]
    assert not ds.X.isna().any().any()
    assert set(ds.noise_cols) <= set(ds.numeric)
    assert not set(ds.noise_cols) & (set(ds.categorical) | set(ds.binary))


def test_unknown_benchmark() -> None:
    with pytest.raises(KeyError):
        load_benchmark("mnist")
    assert set(BENCHMARKS) >= {"breast_cancer", "heart_disease", "wine_quality"}


def test_split_is_stratified_and_repeatable(heart: Dataset) -> None:
    a = split(heart, 3)
    b = split(heart, 3)
    c = split(heart, 4)
    assert a[0].equals(b[0]) and not a[0].equals(c[0])
    assert abs(a[2].mean() - a[3].mean()) < 0.03
    assert len(a[1]) == pytest.approx(0.3 * len(heart.X), abs=1)


def test_dataset_validation() -> None:
    X = pd.DataFrame({"a": [1.0, 2.0]})
    with pytest.raises(ValueError):
        Dataset("x", X, np.array([0]))
    with pytest.raises(ValueError):
        Dataset("x", X, np.array([1, 1]))
    with pytest.raises(ValueError):
        Dataset("x", X, np.array([0, 1]), categorical=("b",))


def test_from_frame_variants() -> None:
    df = pd.DataFrame(
        {
            "x": [1, 2, 3, 4, 5, 6],
            "c": list("ababab"),
            "t": [1, 5, 7, 2, 9, 8],
            "lab": list("yyynnn"),
            "b": [0, 1, 0, 1, 0, 1],
        }
    )
    d1 = from_frame(df.drop(columns=["lab"]), "t", threshold=6)
    assert d1.y.tolist() == [0, 0, 1, 0, 1, 1] and d1.categorical == ("c",) and d1.binary == ("b",)
    d2 = from_frame(df.drop(columns=["t"]), "lab", positive="y")
    assert d2.y.tolist() == [1, 1, 1, 0, 0, 0]
    d3 = from_frame(df.drop(columns=["t", "lab"]), "b")
    assert d3.y.sum() == 3
    with pytest.raises(ValueError, match="not found"):
        from_frame(df, "zzz")
    with pytest.raises(ValueError, match="threshold needs"):
        from_frame(df, "lab", threshold=1)
    with pytest.raises(ValueError, match="positive class"):
        from_frame(df, "t")
