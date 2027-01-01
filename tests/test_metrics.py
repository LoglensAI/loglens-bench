from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.metrics import (
    block_prf,
    f1_grouping_accuracy,
    grouping_accuracy,
    line_prf,
    prf,
    set_prf,
    window_prf,
)


def test_ga_perfect():
    truth = ["A", "A", "B", "B", "C"]
    pred = ["x", "x", "y", "y", "z"]  # same partition, different names
    assert grouping_accuracy(truth, pred) == 1.0


def test_ga_all_wrong_one_big_cluster():
    truth = ["A", "A", "B", "C"]
    pred = ["x", "x", "x", "x"]
    assert grouping_accuracy(truth, pred) == 0.0


def test_ga_oversplit():
    truth = ["A", "A", "A", "A"]
    pred = ["1", "2", "3", "4"]
    assert grouping_accuracy(truth, pred) == 0.0


def test_ga_partial():
    truth = ["A", "A", "A", "B", "B"]
    pred = ["x", "x", "x", "y", "z"]  # A group perfect (3), B split (2 wrong)
    assert abs(grouping_accuracy(truth, pred) - 3 / 5) < 1e-9


def test_ga_empty():
    assert grouping_accuracy([], []) == 0.0


def test_prf_basic():
    p, r, f = prf(tp=8, fp=2, fn=0)
    assert abs(p - 0.8) < 1e-9 and r == 1.0 and abs(f - 16 / 18) < 1e-9


def test_line_prf():
    truth = [True, True, False, False]
    pred = [True, False, True, False]
    p, r, _f = line_prf(truth, pred)
    assert abs(p - 0.5) < 1e-9 and abs(r - 0.5) < 1e-9


def test_window_prf_groups_lines():
    truth = [True, False, False, False]  # w0 positive
    pred = [False, True, False, False]  # w0 positive (same window)
    p, r, f = window_prf(truth, pred, window=2)
    assert p == 1.0 and r == 1.0 and f == 1.0


def test_block_prf():
    blocks = ["b1", "b1", "b2", "b3"]
    pred = [True, False, False, True]  # b1 flagged, b3 flagged
    anomalous = {"b1", "b2"}
    p, r, _f = block_prf(blocks, pred, anomalous)
    assert abs(p - 0.5) < 1e-9 and abs(r - 0.5) < 1e-9




def test_fga_counts_groups_not_messages():
    truth = ["A"] * 8 + ["B", "C"]
    pred = ["x"] * 8 + ["y", "y"]  # the big group right, the two small ones merged
    assert grouping_accuracy(truth, pred) == 0.8
    assert abs(f1_grouping_accuracy(truth, pred) - 2 * 0.5 * (1 / 3) / (0.5 + 1 / 3)) < 1e-9
    assert f1_grouping_accuracy(truth, ["1", "1", "1", "1", "1", "1", "1", "1", "2", "3"]) == 1.0


def test_set_prf_within_universe():
    r = set_prf({"a", "b", "c", "d"}, truth={"a", "b", "z"}, pred={"a", "c", "y"})
    assert (r["tp"], r["fp"], r["fn"]) == (1, 1, 1)
    assert abs(r["f1"] - 0.5) < 1e-9
