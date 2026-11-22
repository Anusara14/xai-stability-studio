"""Checks for the SUS scoring (run with: uv run pytest report -q)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from sus import grade, summarise, sus_score  # noqa: E402


def test_score_extremes_and_midpoint():
    assert sus_score([5, 1] * 5) == 100.0  # best possible answers
    assert sus_score([1, 5] * 5) == 0.0
    assert sus_score([3] * 10) == 50.0


def test_known_example():
    # odd: 4,4,4,5,4 -> 3+3+3+4+3 = 16; even: 2,1,2,1,2 -> 3+4+3+4+3 = 17; (16 + 17) * 2.5
    assert sus_score([4, 2, 4, 1, 4, 2, 5, 1, 4, 2]) == 82.5


def test_rejects_bad_answers():
    with pytest.raises(ValueError):
        sus_score([0] * 10)
    with pytest.raises(ValueError):
        sus_score([3] * 9)


def test_grades():
    assert grade(85) == "A+" and grade(68) == "C" and grade(40) == "F"


def test_summary_and_validation():
    row = {f"q{i}": "3" for i in range(1, 11)} | {f"t{i}": "1" for i in range(1, 6)} | {"comment": ""}
    s = summarise([row | {"participant": "P01"}, row | {"participant": "P02", "t3": "0"}])
    assert s["n"] == 2 and s["mean"] == 50.0 and s["task_completion"]["t3"] == 0.5
    with pytest.raises(ValueError):
        summarise([row | {"participant": "P01"}, row | {"participant": "P01"}])
