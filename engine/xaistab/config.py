"""Study configuration (proposal §11.2, §14; master prompt §2.3–§2.5)."""

from __future__ import annotations

from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

import yaml

MODELS = ("LR", "DT", "EBM", "RF", "XGB")
# configuration -> model that produced it
CONFIG_MODEL = {
    "LR-coef": "LR",
    "DT-imp": "DT",
    "EBM": "EBM",
    "RF-SHAP": "RF",
    "XGB-SHAP": "XGB",
    "RF-LIME": "RF",
    "XGB-LIME": "XGB",
}
CONFIGS = tuple(CONFIG_MODEL)
BUILT_IN = ("LR-coef", "DT-imp", "EBM")
LIME_CONFIGS = ("RF-LIME", "XGB-LIME")
PI_CONFIGS = tuple(f"PI-{m}" for m in MODELS)  # permutation-importance cross-check


@dataclass(frozen=True)
class Scenario:
    """One training-data degradation condition (proposal Table 4)."""

    name: str
    missing: float = 0.0  # fraction of training cells set to NaN
    noise: float = 0.0  # Gaussian noise SD as a fraction of each numeric feature's SD
    mechanism: str = "MCAR"  # MCAR | MAR
    imputer: str = "median"  # median | knn
    family: str = "baseline"  # baseline | missing | noise | combined | mar | knn
    level: float = 0.0  # percent, for curves

    def __post_init__(self) -> None:
        if not 0.0 <= self.missing < 1.0:
            raise ValueError(f"{self.name}: missing must be in [0, 1)")
        if not 0.0 <= self.noise <= 1.0:
            raise ValueError(f"{self.name}: noise must be in [0, 1]")
        if self.mechanism not in ("MCAR", "MAR"):
            raise ValueError(f"{self.name}: unknown mechanism {self.mechanism}")
        if self.imputer not in ("median", "knn"):
            raise ValueError(f"{self.name}: unknown imputer {self.imputer}")


DEFAULT_SCENARIOS = (
    Scenario("S0_baseline"),
    Scenario("S1_miss05", missing=0.05, family="missing", level=5),
    Scenario("S2_miss10", missing=0.10, family="missing", level=10),
    Scenario("S3_miss20", missing=0.20, family="missing", level=20),
    Scenario("S4_miss30", missing=0.30, family="missing", level=30),
    Scenario("S5_noise05", noise=0.05, family="noise", level=5),
    Scenario("S6_noise10", noise=0.10, family="noise", level=10),
    Scenario("S7_noise20", noise=0.20, family="noise", level=20),
    Scenario("S8_comb10", missing=0.10, noise=0.10, family="combined", level=10),
    Scenario("S9_comb20", missing=0.20, noise=0.20, family="combined", level=20),
    Scenario("S10_MAR20", missing=0.20, mechanism="MAR", family="mar", level=20),
    Scenario("S11_miss20_KNN", missing=0.20, imputer="knn", family="knn", level=20),
)


@dataclass(frozen=True)
class StudyConfig:
    """Everything that defines a run. Frozen so a run cannot change its own settings."""

    datasets: tuple[str, ...] = ("breast_cancer", "heart_disease", "wine_quality")
    scenarios: tuple[Scenario, ...] = DEFAULT_SCENARIOS
    repeats: int = 10
    models: tuple[str, ...] = MODELS
    test_size: float = 0.30
    n_local: int = 100  # fixed test instances for local stability (proposal §18)
    lime_samples: int = 800
    lime_floor_runs: int = 3  # extra LIME seeds on the S0 model
    refit_floor: bool = True  # extra model seed on S0 data
    perm_repeats: int = 10
    decoupling_threshold: float = 0.5
    tune: bool = True
    cv_folds: int = 5
    n_jobs: int = -1
    raw_dir: str = "data/raw"
    cache_dir: str = "study/results/cache"
    results_dir: str = "study/results"
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.repeats < 1:
            raise ValueError("repeats must be >= 1")
        if not 0.05 <= self.test_size <= 0.5:
            raise ValueError("test_size must be in [0.05, 0.5]")
        unknown = set(self.models) - set(MODELS)
        if unknown:
            raise ValueError(f"unknown models: {sorted(unknown)}")
        names = [s.name for s in self.scenarios]
        if len(set(names)) != len(names):
            raise ValueError("scenario names must be unique")
        if names[0] != "S0_baseline" or self.scenarios[0].missing or self.scenarios[0].noise:
            raise ValueError("the first scenario must be the clean S0_baseline")

    @property
    def configs(self) -> tuple[str, ...]:
        return tuple(c for c in CONFIGS if CONFIG_MODEL[c] in self.models)

    def scenario(self, name: str) -> Scenario:
        for s in self.scenarios:
            if s.name == name:
                return s
        raise KeyError(name)

    def scenario_index(self, name: str) -> int:
        return [s.name for s in self.scenarios].index(name)


def load_config(path: str | Path) -> StudyConfig:
    """Read a YAML config; paths in it are resolved relative to the YAML's repo root."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    known = {f.name for f in fields(StudyConfig)}
    bad = set(raw) - known
    if bad:
        raise ValueError(f"unknown config keys: {sorted(bad)}")
    if "scenarios" in raw:
        raw["scenarios"] = tuple(Scenario(**s) for s in raw["scenarios"])
    for key in ("datasets", "models"):
        if key in raw:
            raw[key] = tuple(raw[key])
    return StudyConfig(**raw)


def with_overrides(cfg: StudyConfig, **kw: Any) -> StudyConfig:
    return replace(cfg, **kw)
