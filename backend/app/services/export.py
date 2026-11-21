"""Report Export (proposal §17.2): one-click PDF summary (ReportLab) and a zip of tables/figures."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FIGS = [
    ("fig_stability_curves.png", "Explanation stability under degradation"),
    ("fig_performance_curves.png", "Predictive performance (F1 as % of the clean baseline)"),
    ("fig_frontier.png", "Accuracy–stability frontier"),
    ("fig_decoupling_floor.png", "Decoupling and LIME noise floor"),
]
ZIP_PARTS = ("summary.json", "request.json", "pilot_comparison.md", "tuned_params.json")


# The PDF uses ReportLab's built-in Times font (WinAnsi), which has no Greek or ×.
GLYPHS = str.maketrans({"χ": "chi", "²": "2", "ρ": "rho", "×": "x", "≈": "~", "Δ": "delta", "−": "-"})


def _p(text: Any, style: Any) -> Paragraph:
    return Paragraph(escape(str(text).translate(GLYPHS)), style)


def _table(rows: list[list[Any]], widths: list[float] | None = None) -> Table:
    t = Table(rows, colWidths=widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), "Times-Roman", 9),
                ("FONT", (0, 0), (-1, 0), "Times-Bold", 9),
                ("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def _fmt(v: Any) -> str:
    return "–" if v is None or (isinstance(v, float) and v != v) else (f"{v:.3f}" if isinstance(v, float) else str(v))


def build_pdf(run_dir: Path, title: str) -> bytes:
    """Run summary as PDF. Every number is read from the run's summary.json and tables."""
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    st = getSampleStyleSheet()
    for k in ("Title", "Heading2", "BodyText"):
        st[k].fontName = "Times-Bold" if k != "BodyText" else "Times-Roman"
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, title=title, author="XAI Stability Studio"
    )
    m = summary["meta"]
    story: list[Any] = [
        _p(title, st["Title"]),
        _p(
            f"Generated {datetime.now(UTC):%d %b %Y %H:%M} UTC · {m['n_jobs']} jobs · {m['repeats']} repeat(s) · "
            f"configurations: {', '.join(m['configs'])}",
            st["BodyText"],
        ),
        Spacer(1, 8),
        _p("Answers", st["Heading2"]),
    ]
    for k, label in (
        ("rq1", "Performance"),
        ("rq2", "Stability"),
        ("rq3", "Stability vs performance"),
        ("rq4", "Trade-off"),
    ):
        if k in summary:
            story.append(_p(f"{label}: {summary[k]['answer']}", st["BodyText"]))
    story += [Spacer(1, 8), _p("Overall stability by configuration", st["Heading2"])]
    t1 = pd.read_csv(run_dir / "tables" / "T1_overall_stability.csv")
    cols = ["cfg", "family", "spearman", "jaccard5", "cosine", "local_jaccard3", "decoupling"]
    head = ["Configuration", "Family", "Spearman rho", "Top-5 Jaccard", "Cosine", "Local top-3 J", "Decoupling %"]
    pct = "decoupling"  # a percentage: one decimal
    rows = [[f"{r[c]:.1f}" if c == pct and r[c] == r[c] else _fmt(r[c]) for c in cols] for r in t1.to_dict("records")]
    story.append(_table([head] + rows))
    if summary.get("hypotheses"):
        story += [Spacer(1, 8), _p("Hypotheses (rules fixed before the benchmark study)", st["Heading2"])]
        story.append(
            _table(
                [["Hypothesis", "Verdict"]] + [[h["id"], h["verdict"]] for h in summary["hypotheses"]], [4 * cm, 8 * cm]
            )
        )
        story.append(
            _p(
                "Verdicts on custom runs are only indicative: the rules were written for the benchmark scenarios.",
                st["BodyText"],
            )
        )
    for name, caption in FIGS:
        f = run_dir / "figures" / name
        if f.exists():
            img = Image(str(f))
            scale = (A4[0] - 4 * cm) / img.imageWidth
            img.drawWidth, img.drawHeight = img.imageWidth * scale, img.imageHeight * scale
            story += [Spacer(1, 10), img, _p(caption, st["BodyText"])]
    doc.build(story)
    return buf.getvalue()


def build_zip(run_dir: Path) -> bytes:
    """summary + request + tables (CSV) + figures (PNG) + UI JSON. No uploaded raw data."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ZIP_PARTS:
            if (run_dir / name).exists():
                z.write(run_dir / name, name)
        for sub, pattern in (("tables", "*.csv"), ("figures", "*.png"), ("ui", "*.json")):
            for f in sorted((run_dir / sub).glob(pattern)):
                z.write(f, f"{sub}/{f.name}")
    return buf.getvalue()
