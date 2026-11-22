"""The two report diagrams, redrawn from the proposal's Figures 1 and 2 to show what was actually built.

Black outlines on white, serif text, so they print in black and white. Values that come from the study
(repeat count, local instances) are read from study/config.yaml rather than typed in.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import yaml  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).parent / "figures"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 11})


def box(ax, x, y, w, h, text, bold=False):
    ax.add_patch(
        FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.08", fc="white", ec="black", lw=1.4)
    )
    ax.text(
        x + w / 2, y + h / 2, text, ha="center", va="center", fontweight="bold" if bold else "normal", linespacing=1.35
    )


def arrow(ax, x1, y1, x2, y2, both=False):
    style = "<|-|>" if both else "-|>"
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=12, lw=1.4, color="black"))


def framework(cfg: dict) -> Path:
    fig, ax = plt.subplots(figsize=(8.2, 10.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 13.4)
    ax.axis("off")
    full = [
        (
            12.2,
            "1. Public tabular datasets (UCI)\nBreast Cancer Wisconsin • Heart Disease (Cleveland) • Wine Quality (red)",
        ),
        (
            10.9,
            f"2. Stratified 70/30 split, {cfg['repeats']} repeats • clean test set never touched\n"
            "tuning once on clean training data (5-fold CV), then frozen",
        ),
        (
            9.6,
            "3. Training-time degradation (S1–S11)\nMCAR 5–30% • Gaussian noise 5–20% of SD • combined • MAR 20% • KNN check",
        ),
        (8.3, "4. Imputation fitted on the training split only (median; KNN k = 5 as a check)"),
    ]
    for y, t in full:
        box(ax, 0.6, y, 8.8, 1.0, t)
    for y in (12.2, 10.9, 9.6):
        arrow(ax, 5, y, 5, y - 0.3)
    box(
        ax,
        0.1,
        6.5,
        4.6,
        1.4,
        "5a. Interpretable-by-design models\nLogistic Regression • Decision Tree\nExplainable Boosting Machine (EBM)",
    )
    box(ax, 5.3, 6.5, 4.6, 1.4, "5b. Black-box models\nRandom Forest • XGBoost")
    arrow(ax, 4.0, 8.3, 2.6, 7.9)
    arrow(ax, 6.0, 8.3, 7.4, 7.9)
    box(
        ax,
        0.1,
        4.8,
        4.6,
        1.3,
        "6a. Built-in explanations\n|β| • impurity importance • EBM term\nimportance (global and local)",
    )
    box(
        ax,
        5.3,
        4.8,
        4.6,
        1.3,
        f"6b. Post-hoc explanations\nTreeSHAP • LIME ({cfg['lime_samples']} samples)\nLIME-seed and refit noise floors",
    )
    arrow(ax, 2.4, 6.5, 2.4, 6.1)
    arrow(ax, 7.6, 6.5, 7.6, 6.1)
    box(
        ax,
        0.6,
        3.25,
        8.8,
        1.1,
        "7. Importance shares per original feature (sum to 1)\n"
        f"global vectors + {cfg['n_local']} fixed local instances • permutation importance as a cross-check",
    )
    arrow(ax, 2.4, 4.8, 3.6, 4.35)
    arrow(ax, 7.6, 4.8, 6.4, 4.35)
    box(
        ax,
        0.6,
        1.6,
        8.8,
        1.3,
        "8. Comparison with each repeat's clean baseline\n"
        "F1, balanced accuracy, ROC-AUC • Spearman ρ, top-5 Jaccard\ncosine • Kendall's W • decoupling rate",
    )
    arrow(ax, 5, 3.25, 5, 2.85)
    box(
        ax,
        0.6,
        0.25,
        8.8,
        1.1,
        "9. Statistics and trade-off\nFriedman + Nemenyi • Wilcoxon with Holm • AUDC • accuracy–stability frontier",
    )
    arrow(ax, 5, 1.75, 5, 1.35)
    path = OUT / "framework.png"
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def architecture() -> Path:
    fig, ax = plt.subplots(figsize=(9, 7.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 8.4)
    ax.axis("off")
    box(ax, 2.2, 7.4, 5.6, 0.8, "User – web browser", bold=True)
    box(
        ax,
        0.3,
        5.5,
        9.4,
        1.4,
        "Presentation – Next.js 16 (React 19, TypeScript), Tailwind CSS, shadcn/ui, Recharts\n"
        "Overview • Research findings • Datasets • Degradation lab • Models & explainers\n"
        "Run experiment • Stability dashboard • Report export • Methods & glossary",
    )
    box(
        ax,
        0.3,
        3.7,
        9.4,
        1.2,
        "Application – FastAPI REST API\n"
        "validation • process-pool job queue • live progress (SSE) • PDF and zip export • rate limits",
    )
    box(
        ax,
        0.3,
        1.9,
        9.4,
        1.2,
        "Experiment engine – xaistab (Python)\n"
        "degradation • models • built-in / TreeSHAP / LIME explanations • stability metrics • statistics",
    )
    box(ax, 0.3, 0.2, 4.4, 1.1, "Database – SQLite (WAL)\nor PostgreSQL via DATABASE_URL")
    box(ax, 5.3, 0.2, 4.4, 1.1, "File storage\nuploads • run results • figures • reports")
    arrow(ax, 5, 7.4, 5, 6.9, both=True)
    ax.text(5.15, 7.12, "HTTP", style="italic", va="center")
    arrow(ax, 5, 5.5, 5, 4.9, both=True)
    ax.text(5.15, 5.2, "REST / JSON, SSE", style="italic", va="center")
    arrow(ax, 5, 3.7, 5, 3.1, both=True)
    arrow(ax, 3.2, 1.9, 2.5, 1.3, both=True)
    arrow(ax, 6.8, 1.9, 7.5, 1.3, both=True)
    ax.text(5, -0.25, "Deployment: local processes or docker compose", ha="center", style="italic")
    path = OUT / "architecture.png"
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    cfg = yaml.safe_load((ROOT / "study" / "config.yaml").read_text(encoding="utf8"))
    print(framework(cfg), architecture())
