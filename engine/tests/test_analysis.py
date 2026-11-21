"""Hypothesis-verdict logic on synthetic data, plus the end-to-end tiny study."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from xaistab import analysis as A
from xaistab import hypotheses as H
from xaistab.cli import main
from xaistab.config import CONFIGS, DEFAULT_SCENARIOS
from xaistab.report_data import _f, frontier

DEG = [s.name for s in DEFAULT_SCENARIOS[1:]]
DSETS = ["d1", "d2", "d3"]


def synth_S(rho: dict[str, float | dict[str, float]], noise: float = 0.01, seed: int = 0) -> pd.DataFrame:
    """Stability runs where each config has a mean ρ (optionally per scenario)."""
    rng = np.random.default_rng(seed)
    rows = []
    for d in DSETS:
        for s in DEG:
            for r in range(3):
                for c, v in rho.items():
                    m = v[s] if isinstance(v, dict) else v
                    rows.append(
                        {
                            "dataset": d,
                            "scenario": s,
                            "repeat": r,
                            "cfg": c,
                            "spearman": float(np.clip(m + rng.normal(0, noise), -1, 1)),
                        }
                    )
    return pd.DataFrame(rows)


def synth_P(drop: float = 1.0) -> pd.DataFrame:
    rows = []
    for d in DSETS:
        for s in ["S0_baseline", *DEG]:
            for r in range(3):
                for m in ("LR", "DT", "EBM", "RF", "XGB"):
                    rows.append(
                        {
                            "dataset": d,
                            "scenario": s,
                            "repeat": r,
                            "model": m,
                            "f1": 0.9,
                            "f1_drop_pct": 0.0 if s == "S0_baseline" else drop,
                        }
                    )
    return pd.DataFrame(rows)


def test_h1_supported_and_not() -> None:
    good = synth_S({"EBM": 0.9, "LR-coef": 0.88, "RF-LIME": 0.7, "XGB-LIME": 0.65})
    assert H.h1(good)["verdict"] == "supported"
    bad = synth_S({"EBM": 0.6, "LR-coef": 0.6, "RF-LIME": 0.9, "XGB-LIME": 0.9})
    assert H.h1(bad)["verdict"] == "not supported"
    mixed = synth_S({"EBM": 0.9, "LR-coef": 0.6, "RF-LIME": 0.75, "XGB-LIME": 0.75})
    assert H.h1(mixed)["verdict"] == "partly supported"


def test_h2_rule() -> None:
    low = set(A.H2_LOW)
    diverge = {s: (0.9 if s in low else 0.6) for s in DEG}
    S = synth_S({"EBM": 0.9, "RF-SHAP": diverge, "XGB-SHAP": diverge}, noise=0.005)
    out = H.h2(S)
    assert out["verdict"] == "supported" and all(r["comparable_low"] and r["diverges_high"] for r in out["tests"])
    same = synth_S({"EBM": 0.9, "RF-SHAP": 0.6, "XGB-SHAP": 0.6}, noise=0.005)
    assert H.h2(same)["verdict"] in ("partly supported", "not supported")
    assert H.h2(synth_S({"EBM": 0.9}))["verdict"] == "not evaluable"


def test_h3_rule() -> None:
    S = synth_S({c: 0.8 for c in CONFIGS})
    assert H.h3(S, synth_P(drop=1.0))["verdict"] == "supported"  # 20% vs 1%
    assert H.h3(S, synth_P(drop=40.0))["verdict"] == "not supported"


def test_frontier_pareto() -> None:
    S = synth_S({"EBM": 0.9, "RF-SHAP": 0.95, "DT-imp": 0.5}, noise=0)
    P = synth_P()
    P.loc[P.model == "RF", "f1"] = 0.95
    P.loc[P.model == "DT", "f1"] = 0.6
    F = frontier(S, P)
    flags = F[F.scenario == DEG[0]].set_index("cfg").pareto
    assert flags["RF-SHAP"] and not flags["DT-imp"] and not flags["EBM"]


def test_json_rounding() -> None:
    assert _f({"a": np.float64(1 / 3), "b": float("nan"), "c": [np.int64(2), np.bool_(True)]}) == {
        "a": 0.3333,
        "b": None,
        "c": [2, True],
    }


@pytest.mark.slow
def test_tiny_study_end_to_end(tmp_path: Path, raw_dir: Path) -> None:
    """Master prompt §7: breast cancer, 2 repeats, 3 scenarios -> outputs match the schema."""
    cfg = tmp_path / "tiny.yaml"
    cfg.write_text(f"""
datasets: [breast_cancer]
repeats: 2
scenarios:
  - {{name: S0_baseline}}
  - {{name: S3_miss20, missing: 0.20, family: missing, level: 20}}
  - {{name: S7_noise20, noise: 0.20, family: noise, level: 20}}
n_local: 8
lime_samples: 120
lime_floor_runs: 1
perm_repeats: 2
tune: false
n_jobs: 2
raw_dir: {raw_dir.as_posix()}
cache_dir: {(tmp_path / "cache").as_posix()}
results_dir: {(tmp_path / "out").as_posix()}
""")
    assert main(["all", "--config", str(cfg)]) == 0
    out = tmp_path / "out"
    s = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert set(s) >= {"meta", "rq1", "rq2", "rq3", "rq4", "hypotheses", "floors", "audc"}
    assert s["meta"]["n_jobs"] == 6 and s["meta"]["datasets"] == {"breast_cancer": 569}
    assert [h["id"] for h in s["hypotheses"]] == ["H1", "H2", "H3"]
    for h in s["hypotheses"]:
        assert h["verdict"] in ("supported", "partly supported", "not supported", "not evaluable") and h["rule"]
    for k in ("rq1", "rq2", "rq3", "rq4"):
        assert isinstance(s[k]["answer"], str) and len(s[k]["answer"]) > 20
    assert {f["kind"] for f in s["floors"]} == {"lime_seed", "refit"}
    ui = json.loads((out / "ui" / "findings.json").read_text(encoding="utf-8"))
    assert set(ui) >= {"stability_curves", "performance_curves", "frontier", "heatmap", "decoupling", "overall"}
    assert {r["cfg"]: r["spearman"] for r in ui["overall"]} == {r["cfg"]: r["spearman"] for r in s["rq2"]["ranking"]}
    for name in ("T1_overall_stability", "T2_spearman_by_scenario", "T6_wilcoxon_holm", "stability_all_runs"):
        assert (out / "tables" / f"{name}.csv").exists()
    assert len(list((out / "figures").glob("*.png"))) == 7
    ex = json.loads((out / "ui" / "explanations.json").read_text())["breast_cancer"]
    assert len(ex["features"]) == 30 and set(ex["global"]["EBM"]) == {"S0_baseline", "S3_miss20", "S7_noise20"}
    assert abs(sum(ex["global"]["RF-SHAP"]["S0_baseline"]) - 1) < 0.01
    assert len(ex["local"]["instances"]) == 8 and "DT-imp" not in ex["local"]["explanations"]["S0_baseline"]
    with pytest.raises(SystemExit, match="jobs missing"):  # analyze refuses incomplete caches
        _incomplete(tmp_path, raw_dir)


def _incomplete(tmp_path: Path, raw_dir: Path) -> None:
    cfg = tmp_path / "missing.yaml"
    cfg.write_text(
        f"datasets: [iris]\nrepeats: 1\ntune: false\nraw_dir: {raw_dir.as_posix()}\n"
        f"cache_dir: {(tmp_path / 'nocache').as_posix()}\nresults_dir: {(tmp_path / 'x').as_posix()}\n"
    )
    main(["analyze", "--config", str(cfg)])


def test_cli_tune_with_subset_of_models(tmp_path: Path, raw_dir: Path) -> None:
    """A run without tree models must still analyse cleanly (custom runs in the Studio)."""
    cfg = tmp_path / "lr.yaml"
    cfg.write_text(f"""
datasets: [iris]
repeats: 2
models: [LR, DT]
scenarios:
  - {{name: S0_baseline}}
  - {{name: S2_miss10, missing: 0.10, family: missing, level: 10}}
n_local: 5
perm_repeats: 2
cv_folds: 3
n_jobs: 1
raw_dir: {raw_dir.as_posix()}
cache_dir: {(tmp_path / "cache").as_posix()}
results_dir: {(tmp_path / "out").as_posix()}
""")
    assert main(["tune", "--config", str(cfg)]) == 0
    tuned = json.loads((tmp_path / "out" / "tuned_params.json").read_text())
    assert set(tuned["iris"]) == {"LR", "DT"}
    assert main(["all", "--config", str(cfg)]) == 0
    s = json.loads((tmp_path / "out" / "summary.json").read_text(encoding="utf-8"))
    assert s["meta"]["tuned_params"]["iris"]["LR"]["params"]["C"] > 0
    assert s["meta"]["configs"] == ["LR-coef", "DT-imp"]


def test_h2_partial_rules_follow_plan() -> None:
    """PLAN §3: one config meeting nothing and the other only 'comparable' is NOT partial."""
    low = set(A.H2_LOW)
    S = synth_S({"EBM": 0.9, "RF-SHAP": 0.9, "XGB-SHAP": 0.5}, noise=0.005)  # RF comparable, never diverges
    assert H.h2(S)["verdict"] == "not supported"
    div = {s: (0.9 if s in low else 0.6) for s in DEG}
    S2 = synth_S({"EBM": 0.9, "RF-SHAP": div, "XGB-SHAP": 0.5}, noise=0.005)  # RF meets both
    assert H.h2(S2)["verdict"] == "partly supported"
    assert H.h2(synth_S({"EBM": 0.9, "RF-SHAP": div}))["verdict"] == "not evaluable"


def test_h1_needs_all_four_pairs() -> None:
    S = synth_S({"EBM": 0.9, "RF-LIME": 0.5, "LR-coef": 0.9})
    assert H.h1(S)["verdict"] == "not evaluable"


def test_global_only_and_baseline_only_runs(tmp_path: Path, raw_dir: Path) -> None:
    from xaistab.experiment import load_results, run_study
    from xaistab.report_data import analyze

    from .conftest import small_cfg

    cfg = small_cfg(tmp_path, models=("DT",), repeats=2)
    s = analyze(load_results(run_study(cfg)), cfg, figures=True)
    assert s["meta"]["configs"] == ["DT-imp"] and "decoupling" not in s["rq3"]["answer"]
    base_only = small_cfg(tmp_path, models=("LR",), repeats=1, scenarios=cfg.scenarios[:1])
    with pytest.raises(ValueError, match="degraded scenario"):
        analyze(load_results(run_study(base_only)), base_only)


def test_single_repeat_run_has_no_kendall_but_analyses(tmp_path: Path) -> None:
    from xaistab.experiment import load_results, run_study
    from xaistab.report_data import analyze

    from .conftest import small_cfg

    cfg = small_cfg(tmp_path, models=("LR", "RF"), repeats=1)
    s = analyze(load_results(run_study(cfg)), cfg)
    assert s["meta"]["repeats"] == 1
    assert pd.read_csv(tmp_path / "results" / "tables" / "T4_kendall_w.csv").shape[0] == 0
