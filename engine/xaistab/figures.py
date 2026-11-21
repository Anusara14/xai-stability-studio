"""Report figures (PNG). Colour-blind-safe palette (dataviz reference slots 1–7, validated),
plus distinct line styles and markers so every figure still reads in black and white."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .config import CONFIG_MODEL, CONFIGS, MODELS, StudyConfig  # noqa: E402
from .stats import bootstrap_ci  # noqa: E402

PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6"]
COLOR = dict(zip(CONFIGS, PALETTE, strict=True))
LINE = {"LR-coef": "-", "DT-imp": "-", "EBM": "-", "RF-SHAP": "--", "XGB-SHAP": "--", "RF-LIME": ":", "XGB-LIME": ":"}
MARK = {"LR-coef": "o", "DT-imp": "s", "EBM": "D", "RF-SHAP": "^", "XGB-SHAP": "v", "RF-LIME": "<", "XGB-LIME": ">"}
MODEL_CFG = {"LR": "LR-coef", "DT": "DT-imp", "EBM": "EBM", "RF": "RF-SHAP", "XGB": "XGB-SHAP"}
INK, MUTED = "#0b0b0b", "#52514e"

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.6,
        "savefig.dpi": 220,
        "savefig.bbox": "tight",
    }
)


def _curve(
    ax: plt.Axes,
    df: pd.DataFrame,
    key: str,
    items: list[str],
    scen: list[tuple[str, float]],
    value: str,
    start: dict[str, float] | None,
    style: dict[str, str],
) -> None:
    for it in items:
        xs, ys, lo, hi = [], [], [], []
        if start is not None:
            xs.append(0.0)
            ys.append(start[it])
            lo.append(0.0)
            hi.append(0.0)  # noqa: E702
        for name, lvl in scen:
            v = df[(df[key] == it) & (df.scenario == name)][value].dropna()
            if v.empty:
                continue
            m = float(v.mean())
            a, b = bootstrap_ci(v.to_numpy())
            xs.append(lvl)
            ys.append(m)
            lo.append(m - a)
            hi.append(b - m)  # noqa: E702
        c = style[it]
        ax.set_xticks([0.0, *[lvl for _, lvl in scen]])
        ax.errorbar(
            xs,
            ys,
            yerr=[lo, hi],
            color=COLOR[c],
            ls=LINE[c],
            marker=MARK[c],
            ms=5,
            lw=1.8,
            capsize=2,
            label=it,
            markeredgecolor="white",
            markeredgewidth=0.6,
        )


def _fam(cfg: StudyConfig, fam: str) -> list[tuple[str, float]]:
    return [(s.name, s.level) for s in cfg.scenarios if s.family == fam]


def stability_curves(S: pd.DataFrame, cfg: StudyConfig, out: Path) -> Path:
    items = [c for c in CONFIGS if c in set(S.cfg)]
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    one = dict.fromkeys(items, 1.0)
    _curve(ax[0], S, "cfg", items, _fam(cfg, "missing"), "spearman", one, {c: c for c in items})
    _curve(ax[1], S, "cfg", items, _fam(cfg, "noise"), "spearman", one, {c: c for c in items})
    ax[0].set(
        xlabel="Missing cells in training data (%)",
        ylabel="Global stability (Spearman ρ vs clean S0)",
        title="(a) Missingness (MCAR)",
    )
    ax[1].set(xlabel="Gaussian noise (% of feature SD)", title="(b) Noise")
    ax[1].legend(fontsize=8, frameon=False, loc="lower left", ncol=2)
    return _save(fig, out / "fig_stability_curves.png")


def performance_curves(P: pd.DataFrame, cfg: StudyConfig, out: Path) -> Path:
    items = [m for m in MODELS if m in set(P.model)]
    P = P.assign(f1_rel=100 - P.f1_drop_pct)  # % of the same repeat's clean F1: removes dataset level
    base = dict.fromkeys(items, 100.0)
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for a, fam, xl in (
        (ax[0], "missing", "Missing cells in training data (%)"),
        (ax[1], "noise", "Gaussian noise (% of feature SD)"),
    ):
        _curve(a, P, "model", items, _fam(cfg, fam), "f1_rel", base, MODEL_CFG)
        a.set_xlabel(xl)
    ax[0].set(ylabel="F1 as % of clean-baseline F1", title="(a) Missingness (MCAR)")
    ax[1].set_title("(b) Noise")
    ax[1].legend(fontsize=8, frameon=False, loc="lower left")
    return _save(fig, out / "fig_performance_curves.png")


def _place_labels(xy: np.ndarray, span: np.ndarray, min_gap: float = 0.06) -> np.ndarray:
    """Greedy vertical de-overlap of labels in axis-normalised units."""
    pos = (xy - xy.min(0)) / np.where(span > 0, span, 1)
    order = np.argsort(-pos[:, 1])
    placed: list[np.ndarray] = []
    out = pos.copy()
    for i in order:
        p = pos[i].copy()
        while any(abs(p[1] - q[1]) < min_gap and abs(p[0] - q[0]) < 0.25 for q in placed):
            p[1] -= min_gap / 2
        placed.append(p)
        out[i] = p
    return out * np.where(span > 0, span, 1) + xy.min(0)


def frontier(Fr: pd.DataFrame, out: Path) -> Path:
    d = (
        Fr[Fr.scenario != "S0_baseline"]
        .groupby("cfg")[["f1", "spearman"]]
        .mean()
        .reindex([c for c in CONFIGS if c in set(Fr.cfg)])
    )
    fig, ax = plt.subplots(figsize=(6.8, 4.8))
    for c, r in d.iterrows():
        ax.scatter(r.f1, r.spearman, s=90, color=COLOR[c], marker=MARK[c], edgecolor=INK, lw=0.6, zorder=3, label=c)
    xy = d[["f1", "spearman"]].to_numpy()
    span = np.ptp(xy, axis=0)
    lab = _place_labels(xy, span)
    for (c, r), (lx, ly) in zip(d.iterrows(), lab, strict=True):
        ax.annotate(
            c,
            (r.f1, r.spearman),
            xytext=(lx + span[0] * 0.03, ly),
            fontsize=9,
            color=INK,
            va="center",
            arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.5},
        )
    ax.set(xlabel="Mean F1 across degraded scenarios", ylabel="Mean stability (Spearman ρ)")
    ax.set_xlim(xy[:, 0].min() - span[0] * 0.1, xy[:, 0].max() + span[0] * 0.45)
    return _save(fig, out / "fig_frontier.png")


def heatmap(T2: pd.DataFrame, out: Path) -> Path:
    fig, ax = plt.subplots(figsize=(10, 3.9))
    v = T2.to_numpy(dtype=float)
    im = ax.imshow(v, cmap="Blues", vmin=max(0.0, np.nanmin(v) - 0.05), vmax=1.0, aspect="auto")
    ax.set_xticks(range(T2.shape[1]), [c.split("_", 1)[1] for c in T2.columns], rotation=35, ha="right")
    ax.set_yticks(range(T2.shape[0]), list(T2.index))
    ax.grid(False)
    mid = (np.nanmin(v) + 1) / 2
    for i in range(v.shape[0]):
        for j in range(v.shape[1]):
            ax.text(
                j, i, f"{v[i, j]:.2f}", ha="center", va="center", fontsize=8, color="white" if v[i, j] > mid else INK
            )
    fig.colorbar(im, ax=ax, label="Spearman ρ")
    return _save(fig, out / "fig_heatmap.png")


def mean_ranks(fr: dict, out: Path) -> Path:
    rk = pd.Series(fr["mean_ranks"]).sort_values()
    cd = fr["critical_difference"]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.barh(rk.index, rk.values, color=[COLOR.get(c, MUTED) for c in rk.index], edgecolor=INK, lw=0.5, height=0.6)
    y = len(rk) - 0.3  # critical-difference bar under the last bar, clear of the title
    ax.errorbar(rk.min(), y, xerr=[[0], [cd]], color=INK, capsize=3, lw=1.2)
    ax.text(rk.min() + cd + 0.08, y, f"Nemenyi CD = {cd:.2f}", va="center", fontsize=8, color=INK)
    ax.invert_yaxis()
    ax.set(xlabel="Mean rank of stability (1 = most stable)")
    p_txt = "p < 0.001" if fr["p"] < 0.001 else f"p = {fr['p']:.3f}"
    ax.set_title(f"Friedman χ² = {fr['chi2']:.1f}, {p_txt}, {fr['n_blocks']} blocks", fontsize=10)
    return _save(fig, out / "fig_mean_ranks.png")


def decoupling_floor(T9: pd.DataFrame, floors: pd.DataFrame, S: pd.DataFrame, out: Path) -> Path:
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.9))
    d = T9.set_index("cfg")
    x = np.arange(len(d))
    hatches = {"decoupling_any": "", "decoupling": "///", "decoupling_top1": "..."}
    names = {
        "decoupling_any": "any top-3 change (pilot rule)",
        "decoupling": "top-1 changed or J3 < 0.5 (primary)",
        "decoupling_top1": "top-1 feature changed (strictest)",
    }
    for k, (col, h) in enumerate(hatches.items()):
        ax[0].bar(x + (k - 1) * 0.27, d[col], 0.27, color="white", edgecolor=INK, hatch=h, lw=0.6, label=names[col])
    ax[0].set_xticks(x, d.index, rotation=30, ha="right")
    ax[0].set(ylabel="% of test instances", title="(a) Same prediction, changed explanation")
    ax[0].set_ylim(0, d[list(hatches)].to_numpy().max() * 1.35)
    ax[0].legend(fontsize=7, frameon=False, loc="upper left", ncol=1)
    lime = [c for c in ("RF-LIME", "XGB-LIME") if c in set(floors.cfg)]
    fl = floors[floors.kind == "lime_seed"].set_index("cfg").spearman
    dv = [S[S.cfg == c].spearman.mean() for c in lime]
    xi = np.arange(len(lime))
    ax[1].bar(
        xi - 0.18,
        [fl[c] for c in lime],
        0.36,
        color="#c3c2b7",
        edgecolor=INK,
        lw=0.5,
        label="LIME seed only (noise floor)",
    )
    ax[1].bar(
        xi + 0.18, dv, 0.36, color=MUTED, edgecolor=INK, lw=0.5, hatch="///", label="Degraded data (all scenarios)"
    )
    ax[1].set_xticks(xi, lime)
    ax[1].set(ylabel="Spearman ρ", title="(b) LIME randomness vs data-induced change")
    ax[1].set_ylim(0, 1.3)
    ax[1].set_yticks(np.arange(0, 1.01, 0.2))
    ax[1].legend(fontsize=8, frameon=False, loc="upper center", ncol=2)
    return _save(fig, out / "fig_decoupling_floor.png")


def kendall(T4: pd.DataFrame, out: Path) -> Path:
    fig, ax = plt.subplots(figsize=(10, 3.9))
    x = np.arange(T4.shape[1])
    for c in T4.index:
        ax.plot(
            x, T4.loc[c], color=COLOR.get(c, MUTED), ls=LINE.get(c, "-"), marker=MARK.get(c, "o"), lw=1.6, ms=5, label=c
        )
    ax.set_xticks(x, [s.split("_", 1)[1] for s in T4.columns], rotation=35, ha="right")
    ax.set(ylabel="Kendall's W across repeats", ylim=(0, 1.02))
    ax.legend(fontsize=8, frameon=False, ncol=4, loc="lower left")
    return _save(fig, out / "fig_kendall_w.png")


def _save(fig: plt.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def _main_rows(t: pd.DataFrame) -> pd.DataFrame:
    """The 7 configurations only; the permutation cross-check (PI-*) is reported in table T11."""
    return t.loc[[c for c in CONFIGS if c in t.index]]


def all_figures(T: dict[str, pd.DataFrame], summary: dict, cfg: StudyConfig, out: str | Path) -> list[Path]:
    o = Path(out)
    S = T["stability_all_runs"]
    main = S[S.cfg.isin(CONFIGS)]
    paths = [
        stability_curves(main, cfg, o),
        performance_curves(T["performance_all_runs"], cfg, o),
        frontier(T["T12_frontier"], o),
        heatmap(_main_rows(T["T2_spearman_by_scenario"]), o),
        kendall(_main_rows(T["T4_kendall_w"]), o),
    ]
    fr = summary.get("rq2", {}).get("friedman_stability")
    if fr:
        paths.append(mean_ranks(fr, o))
    if "T10_floors" in T and {"RF", "XGB"} & {CONFIG_MODEL[c] for c in set(main.cfg)}:
        paths.append(decoupling_floor(T["T9_decoupling_sensitivity"], T["T10_floors"], main, o))
    return paths
