"""Training-data degradation (proposal §14; master prompt §2.3). Only training data are passed in."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import pointbiserialr

from .config import Scenario

MAR_HIGH, MAR_LOW = 1.5, 0.5  # missing-rate multipliers above / below the driver median


def choose_mar_driver(X: pd.DataFrame, y: np.ndarray, numeric: list[str]) -> str:
    """Rule (PLAN §2.8): the numeric feature with the largest |point-biserial r| with the
    target on the clean training split. Ties go to the first column, so the choice is stable."""
    if not numeric:
        raise ValueError("MAR needs at least one numeric feature")
    scores = []
    for c in numeric:
        col = X[c].to_numpy(dtype=float)
        r = 0.0 if np.nanstd(col) == 0 else abs(pointbiserialr(y, col).statistic)
        scores.append(0.0 if np.isnan(r) else r)
    return numeric[int(np.argmax(scores))]


def add_noise(X: pd.DataFrame, cols: list[str], k: float, rng: np.random.Generator) -> pd.DataFrame:
    """x' = x + N(0, (k·σ_j)²) for each listed column; σ_j from the clean training column."""
    out = X.copy()
    for c in cols:
        sd = float(X[c].std(ddof=1))
        if sd > 0:
            out[c] = X[c] + rng.normal(0.0, k * sd, len(X))
    return out


def mcar_mask(shape: tuple[int, int], rate: float, rng: np.random.Generator) -> np.ndarray:
    return rng.random(shape) < rate


def mar_mask(X: pd.DataFrame, driver: str, rate: float, rng: np.random.Generator) -> np.ndarray:
    """Cells in every other column go missing with probability 1.5·rate when the driver is
    above its median and 0.5·rate otherwise; the driver itself stays fully observed. The rate
    on the other columns is scaled by p/(p−1) so the overall cell rate still equals `rate`."""
    n_cols = X.shape[1]
    if n_cols < 2:
        raise ValueError("MAR needs at least two columns")
    hi = (X[driver] > X[driver].median()).to_numpy()
    h = float(hi.mean())  # < 0.5 when the driver has ties at the median
    eff = rate * n_cols / (n_cols - 1) / (MAR_HIGH * h + MAR_LOW * (1 - h))
    p = np.clip(np.where(hi, eff * MAR_HIGH, eff * MAR_LOW), 0.0, 1.0)[:, None]
    mask = rng.random(X.shape) < p
    mask[:, X.columns.get_loc(driver)] = False
    return mask


def degrade(
    X: pd.DataFrame,
    scenario: Scenario,
    noise_cols: list[str],
    rng: np.random.Generator,
    mar_driver: str | None = None,
) -> pd.DataFrame:
    """Return a degraded copy of the training table: noise first, then missingness."""
    out = add_noise(X, noise_cols, scenario.noise, rng) if scenario.noise > 0 else X.copy()
    if scenario.missing > 0:
        if scenario.mechanism == "MAR":
            if mar_driver is None:
                raise ValueError("MAR scenario needs a driver column")
            mask = mar_mask(out, mar_driver, scenario.missing, rng)
        else:
            mask = mcar_mask(out.shape, scenario.missing, rng)
        out = out.mask(mask)
    return out


def missing_rate(X: pd.DataFrame) -> float:
    return float(X.isna().to_numpy().mean())
