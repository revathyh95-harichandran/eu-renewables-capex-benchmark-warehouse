"""Tests for the flag scoring."""

import pandas as pd
import pytest

import evaluate_flags as ev


def test_precision_and_recall_on_toy_data():
    quotes = pd.DataFrame({
        "gap_pct": [30.0, 18.0, 12.0, 2.0, -5.0],
        "is_planted_overprice": [True, True, False, False, True],
    })
    result = ev.evaluate(quotes, thresholds=[10, 20]).set_index("threshold_pct")
    # 10 %: flags 30, 18, 12 -> 2 true, 1 false; misses the -5 % planted one.
    assert result.loc[10, "precision"] == pytest.approx(2 / 3)
    assert result.loc[10, "recall"] == pytest.approx(2 / 3)
    # 20 %: flags only 30 -> precision 1, recall 1/3.
    assert result.loc[20, "precision"] == 1.0
    assert result.loc[20, "recall"] == pytest.approx(1 / 3)


def test_pick_threshold_prefers_best_f1_then_lower():
    results = pd.DataFrame({"threshold_pct": [10, 15, 20], "f1": [0.5, 0.9, 0.9]})
    assert ev.pick_threshold(results) == 15
