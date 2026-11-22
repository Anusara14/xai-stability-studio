"""Turn the Google Form's CSV download into study/usability/responses.csv.

    uv run python report/import_form.py "XAI Stability Studio – usability test.csv"
    uv run python report/sus.py

In the form, open Responses → ⋮ → Download responses (.csv). Columns are matched by their titles from
docs/usability/create_sus_form.gs, so the order in the download does not matter. Rows are checked as they are
read: a bad participant code, a missing answer or a duplicate code stops the import instead of being guessed.
"""

from __future__ import annotations

import csv
import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "study" / "usability" / "responses.csv"
FIELDS = ["participant", "date", *[f"t{i}" for i in range(1, 6)], *[f"q{i}" for i in range(1, 11)], "comment"]
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d")


def _iso(value: str) -> str:
    for f in DATE_FORMATS:
        try:
            return dt.datetime.strptime(value.strip(), f).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"unreadable date {value!r}")


def _columns(header: list[str]) -> dict[str, int]:
    """Map our field names to the column positions in the form's download."""
    cols: dict[str, int] = {}
    for i, title in enumerate(header):
        t = title.strip()
        if t == "Participant code":
            cols["participant"] = i
        elif t == "Date":
            cols["date"] = i
        elif m := re.match(r"Task (\d):", t):
            cols[f"t{m.group(1)}"] = i
        elif m := re.match(r"(\d{1,2})\. ", t):
            cols[f"q{m.group(1)}"] = i
        elif t.startswith("Is there anything"):
            cols["comment"] = i
    missing = [f for f in FIELDS if f not in cols and f != "comment"]
    if missing:
        raise ValueError(f"the download has no column for {missing}; was the form changed?")
    return cols


def convert(rows: list[list[str]]) -> list[dict[str, str]]:
    cols = _columns(rows[0])
    out: list[dict[str, str]] = []
    for n, row in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in row):
            continue
        get = lambda f, row=row: row[cols[f]].strip() if f in cols and cols[f] < len(row) else ""  # noqa: E731
        rec = {"participant": get("participant"), "date": _iso(get("date")), "comment": get("comment")}
        if not re.fullmatch(r"P\d{2}", rec["participant"]):
            raise ValueError(f"line {n}: participant code {rec['participant']!r} is not like P01")
        for i in range(1, 6):
            v = get(f"t{i}")
            if v not in ("Completed without help", "Not completed"):
                raise ValueError(f"line {n}: task {i} answer {v!r} is not one of the form's choices")
            rec[f"t{i}"] = "1" if v == "Completed without help" else "0"
        for i in range(1, 11):
            v = get(f"q{i}")
            if v not in {"1", "2", "3", "4", "5"}:
                raise ValueError(f"line {n}: statement {i} answer {v!r} is not 1–5")
            rec[f"q{i}"] = v
        out.append(rec)
    codes = [r["participant"] for r in out]
    if len(set(codes)) != len(codes):
        raise ValueError(f"participant codes are repeated: {sorted({c for c in codes if codes.count(c) > 1})}")
    return out


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: python report/import_form.py <downloaded-responses.csv>")
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if len(rows) < 2:
        sys.exit("the download has no responses yet")
    try:
        recs = convert(rows)
    except ValueError as e:
        sys.exit(f"not imported: {e}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(recs)
    print(f"imported {len(recs)} participant(s) into {OUT.relative_to(ROOT)}; now run: uv run python report/sus.py")


if __name__ == "__main__":
    main()
