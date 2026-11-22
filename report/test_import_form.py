"""Checks for the Google Form importer, using a made-up download (never written to study/usability)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from import_form import convert  # noqa: E402

STATEMENTS = [f"{i}. statement {i}" for i in range(1, 11)]
HEADER = ["Timestamp", "Participant code", "Date", *[f"Task {i}: task {i}" for i in range(1, 6)], *STATEMENTS]
HEADER += ["Is there anything you would change?"]


def row(code="P01", date="11/25/2026", tasks=("Completed without help",) * 5, answers=("4",) * 10, comment=""):
    return ["11/25/2026 10:00:00", code, date, *tasks, *answers, comment]


def test_converts_a_download():
    recs = convert([HEADER, row(), row("P02", "2026-11-25", ("Not completed",) * 5, ("2",) * 10, "Bigger buttons")])
    assert recs[0]["participant"] == "P01" and recs[0]["date"] == "2026-11-25" and recs[0]["t1"] == "1"
    assert recs[1]["t5"] == "0" and recs[1]["q10"] == "2" and recs[1]["comment"] == "Bigger buttons"


def test_column_order_does_not_matter():
    order = list(reversed(range(len(HEADER))))
    recs = convert([[HEADER[i] for i in order], [row()[i] for i in order]])
    assert recs[0]["q1"] == "4"


@pytest.mark.parametrize(
    "bad",
    [row(code="Alice"), row(answers=("6",) * 10), row(tasks=("Yes",) * 5), row(date="tomorrow")],
)
def test_rejects_bad_rows(bad):
    with pytest.raises(ValueError):
        convert([HEADER, bad])


def test_rejects_duplicate_codes_and_changed_forms():
    with pytest.raises(ValueError, match="repeated"):
        convert([HEADER, row(), row()])
    with pytest.raises(ValueError, match="no column"):
        convert([HEADER[:-3], row()[:-3]])
