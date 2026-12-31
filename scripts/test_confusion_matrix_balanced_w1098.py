import json

import pytest

from confusion_matrix import analyze, main

# Imbalanced: 90 majority "a" (all correct), 10 minority "b" (half correct).
ROWS = [("a", "a")] * 90 + [("b", "b")] * 5 + [("a", "b")] * 5


def test_balanced_accuracy_is_mean_recall_not_accuracy():
    r = analyze(ROWS)
    assert r["accuracy"] == pytest.approx(0.95)
    # recalls: a=1.0, b=0.5 -> balanced 0.75, far below accuracy.
    assert r["balanced_accuracy"] == pytest.approx(0.75)
    assert r["balanced_accuracy"] < r["accuracy"]


def test_balanced_accuracy_excludes_absent_classes():
    # "d" has support 0: macro_recall dilutes it, balanced_accuracy must not.
    r = analyze(ROWS, labels=["a", "b", "d"])
    assert r["macro_recall"] == pytest.approx((1.0 + 0.5 + 0.0) / 3)
    assert r["balanced_accuracy"] == pytest.approx(0.75)


def test_balanced_accuracy_perfect_and_zero():
    assert analyze([("a", "a"), ("b", "b")])["balanced_accuracy"] == 1.0
    assert analyze([("b", "a"), ("a", "b")])["balanced_accuracy"] == 0.0


def test_cli_json_and_threshold_and_plain(capsys):
    assert main(["--generate", "100", "--seed", "42", "--mode", "bad",
                 "--min-balanced-accuracy", "0.5", "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["balanced_accuracy"] == pytest.approx(0.0)
    assert main(["--generate", "100", "--seed", "42", "--mode", "good",
                 "--min-balanced-accuracy", "0.5"]) == 0
    assert "balanced_accuracy=" in capsys.readouterr().out
