"""Request/response models. Every bound here is a trust boundary (master prompt §5)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DATASET_ID = r"^(breast_cancer|heart_disease|wine_quality|u_[0-9a-f]{32})$"
EXPERIMENT_ID = r"^e_[0-9a-f]{32}$"
Model = Literal["LR", "DT", "EBM", "RF", "XGB"]
ALL_MODELS: list[Model] = ["LR", "DT", "EBM", "RF", "XGB"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TargetSpec(Strict):
    column: str = Field(min_length=1, max_length=200)
    positive: str | None = Field(default=None, max_length=200)
    threshold: float | None = None

    @model_validator(mode="after")
    def one_rule(self) -> TargetSpec:
        if self.positive is not None and self.threshold is not None:
            raise ValueError("give either a positive class or a threshold, not both")
        return self


class ScenarioIn(Strict):
    missing: float = Field(0.0, ge=0.0, le=0.5)
    noise: float = Field(0.0, ge=0.0, le=0.5)
    mechanism: Literal["MCAR", "MAR"] = "MCAR"
    imputer: Literal["median", "knn"] = "median"

    @model_validator(mode="after")
    def not_clean(self) -> ScenarioIn:
        if self.missing == 0 and self.noise == 0:
            raise ValueError("a degraded scenario needs missingness or noise (the clean baseline is added for you)")
        if self.mechanism == "MAR" and self.missing == 0:
            raise ValueError("MAR needs a missing rate above 0")
        return self


class ExperimentIn(Strict):
    dataset_id: str = Field(pattern=DATASET_ID)
    target: TargetSpec | None = None
    models: list[Model] = Field(default_factory=lambda: list(ALL_MODELS), min_length=1)
    scenarios: list[ScenarioIn] = Field(min_length=1, max_length=8)
    repeats: int = Field(3, ge=1, le=5)
    n_local: int = Field(20, ge=5, le=30)
    lime_samples: int = Field(300, ge=100, le=500)
    tune: bool = False

    @field_validator("models")
    @classmethod
    def unique_models(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("models must be unique")
        return v


class DegradeIn(Strict):
    dataset_id: str = Field(pattern=DATASET_ID)
    target: TargetSpec | None = None
    missing: float = Field(0.0, ge=0.0, le=0.5)
    noise: float = Field(0.0, ge=0.0, le=0.5)
    mechanism: Literal["MCAR", "MAR"] = "MCAR"
    n_rows: int = Field(12, ge=5, le=50)


class ExperimentOut(BaseModel):
    id: str
    status: str
    done: int
    total: int
    error: str | None
    estimate_s: int | None
    created_at: datetime
    updated_at: datetime
    request: dict


class Estimate(BaseModel):
    jobs: int
    seconds: int
    warnings: list[str]
