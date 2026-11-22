"""Score the System Usability Scale responses in study/usability/responses.csv.

    uv run python report/sus.py

Writes report/evidence/sus.json for the report. With no responses file it writes nothing and removes any old
evidence, so the report can never show scores that were not collected. See docs/usability/README.md.
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RESPONSES = ROOT / "study" / "usability" / "responses.csv"
OUT = Path(__file__).parent / "evidence" / "sus.json"
ITEMS = [f"q{i}" for i in range(1, 11)]
TASKS = [f"t{i}" for i in range(1, 6)]
# Curved grading scale (Sauro–Lewis), as summarised by Lewis (2018): lower bound of each grade.
GRADES = [(84.1, "A+"), (80.8, "A"), (78.9, "A-"), (77.2, "B+"), (74.1, "B"), (72.6, "B-"), (71.1, "C+"),
          (65.0, "C"), (62.7, "C-"), (51.7, "D"), (0.0, "F")]  # fmt: skip


def sus_score(answers: list[int]) -> float:
    """Brooke (1996): odd items contribute answer − 1, even items 5 − answer; the sum × 2.5 gives 0–100."""
    if len(answers) != 10 or any(a not in (1, 2, 3, 4, 5) for a in answers):
        raise ValueError(f"SUS needs ten answers from 1 to 5, got {answers}")
    return 2.5 * sum(a - 1 if i % 2 == 0 else 5 - a for i, a in enumerate(answers))


def grade(score: float) -> str:
    return next(g for lo, g in GRADES if score >= lo)


def summarise(rows: list[dict[str, str]]) -> dict:
    ids = [r["participant"].strip() for r in rows]
    if len(set(ids)) != len(ids) or not all(ids):
        raise ValueError("every row needs a unique participant code")
    scores = [sus_score([int(r[q]) for q in ITEMS]) for r in rows]
    for r in rows:
        if any(r[t].strip() not in ("0", "1") for t in TASKS):
            raise ValueError(f"{r['participant']}: task results must be 0 or 1")
    n = len(scores)
    mean = statistics.fmean(scores)
    sd = statistics.stdev(scores) if n > 1 else 0.0
    half = stats.t.ppf(0.975, n - 1) * sd / n**0.5 if n > 1 else float("nan")
    return {
        "n": n,
        "scores": scores,
        "mean": mean,
        "sd": sd,
        "median": statistics.median(scores),
        "ci_lo": max(0.0, mean - half),  # SUS cannot leave 0–100
        "ci_hi": min(100.0, mean + half),
        "grade": grade(mean),
        "task_completion": {t: sum(int(r[t]) for r in rows) / n for t in TASKS},
        "item_means": {q: statistics.fmean(int(r[q]) for r in rows) for q in ITEMS},
        "comments": [r["comment"].strip() for r in rows if r.get("comment", "").strip()],
    }


def main() -> None:
    if not RESPONSES.exists():
        OUT.unlink(missing_ok=True)
        print(f"no responses yet ({RESPONSES.relative_to(ROOT)}); the report will say the test has not been run")
        return
    with RESPONSES.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        sys.exit("responses.csv has no rows")
    s = summarise(rows)
    OUT.write_text(json.dumps(s, indent=1), encoding="utf-8")
    print(f"n = {s['n']}, mean SUS {s['mean']:.1f} (95% CI {s['ci_lo']:.1f}–{s['ci_hi']:.1f}), grade {s['grade']}")


if __name__ == "__main__":
    main()
