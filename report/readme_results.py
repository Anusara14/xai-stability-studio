"""Fill the README's results block from study/results/summary.json (no hand-typed numbers in the README either).

uv run python report/readme_results.py          # rewrite the block
uv run python report/readme_results.py --check  # exit 1 if the README is out of date (CI)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- results:start -->", "<!-- results:end -->"


def block() -> str:
    s = json.loads((ROOT / "study" / "results" / "summary.json").read_text(encoding="utf8"))
    m, rk, fr = s["meta"], s["rq2"]["ranking"], s["rq2"]["friedman_stability"]
    dec = [d["decoupling"] for d in s["rq3"]["decoupling"]]
    best = s["rq4"]["best_per_scenario"]
    top = max({b["cfg"] for b in best}, key=lambda c: sum(b["cfg"] == c for b in best))
    rows = "\n".join(f"| {i} | {r['cfg']} | {r['family']} | {r['spearman']:.3f} |" for i, r in enumerate(rk, 1))
    hyp = "\n".join(f"- **{h['id']}** – {h['verdict']}" for h in s["hypotheses"])
    return f"""{START}
_Generated from `study/results/summary.json` by `report/readme_results.py`._

{len(m["datasets"])} UCI datasets × {len(m["scenarios"])} scenarios × {m["repeats"]} repeats = **{m["n_jobs"]} training runs**,
{len(m["configs"])} model–explanation configurations, each compared with its own clean baseline.

- **RQ1 – performance barely moves.** The largest mean relative F1 drop in any scenario was
  {s["rq1"]["max_mean_f1_drop_pct"]:.1f}%.
- **RQ2 – explanations do.** Configurations differ significantly in stability (Friedman χ² = {fr["chi2"]:.1f},
  {fr["n_blocks"]} blocks). Mean Spearman ρ against the clean baseline:

| Rank | Configuration | Family | Mean ρ |
|---:|---|---|---:|
{rows}

- **RQ3 – explanations change faster than predictions** for {s["rq3"]["n_faster"]} of {s["rq3"]["n_configs"]}
  configurations (median loss ratio {s["rq3"]["median_loss_ratio"]:.1f}×); {min(dec):.1f}–{max(dec):.1f}% of
  unchanged predictions came with a changed local explanation.
- **RQ4 – best trade-off:** {top} in {sum(b["cfg"] == top for b in best)} of {len(best)} degraded scenarios.

Pre-registered hypotheses:

{hyp}
{END}"""


def main() -> None:
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf8")
    new = re.sub(re.escape(START) + ".*?" + re.escape(END), lambda _: block(), text, flags=re.S)
    if "--check" in sys.argv:
        sys.exit(0 if new == text else "README results block is out of date: run report/readme_results.py")
    readme.write_text(new, encoding="utf8")
    print("README results block updated")


if __name__ == "__main__":
    main()
