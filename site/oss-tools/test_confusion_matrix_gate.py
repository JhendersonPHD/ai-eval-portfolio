import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from confusion_matrix_gate import (demo_data, main, metrics_from_counts,  # noqa: E402
                                   score_confusion_matrix)

HERE = Path(__file__).resolve().parent

def test_metrics_values():
    # tp=38 fp=6 tn=42 fn=14: total 100, acc .80, prec 38/44=.8636,
    # rec 38/52=.7308, spec 42/48=.875, bal-acc .8029
    r = metrics_from_counts(38, 6, 42, 14)
    assert r["total"] == 100 and r["accuracy"] == 0.8
    assert r["precision"] == 0.8636 and r["recall"] == 0.7308
    assert r["specificity"] == 0.875 and r["balanced_accuracy"] == 0.8029
    assert r["f1"] == round(2 * 0.8636 * 0.7308 / (0.8636 + 0.7308), 4)

def test_zero_denominators_no_crash():
    r = metrics_from_counts(0, 0, 0, 0)
    assert r == {"tp": 0, "fp": 0, "tn": 0, "fn": 0, "total": 0, "accuracy": 0.0,
                 "precision": 0.0, "recall": 0.0, "specificity": 0.0, "f1": 0.0,
                 "balanced_accuracy": 0.0}
    assert metrics_from_counts(0, 0, 10, 0)["specificity"] == 1.0

def test_demo_passes_default_floor_and_fixture_file():
    assert score_confusion_matrix(demo_data())["passes"] is True
    fixture = json.loads((HERE / "confusion_matrix_gate_example.json").read_text())
    assert fixture == demo_data()
    assert score_confusion_matrix(fixture)["balanced_accuracy"] == 0.8029

def test_list_sums_before_scoring():
    # Split demo into two rows: summed result must equal the single-row result.
    split = [{"tp": 20, "fp": 3, "tn": 20, "fn": 7},
             {"tp": 18, "fp": 3, "tn": 22, "fn": 7}]
    assert score_confusion_matrix(split) == score_confusion_matrix(demo_data())

def test_bad_inputs_raise():
    for bad in ({"tp": -1, "fp": 0, "tn": 0, "fn": 0}, {"tp": 1.5, "fp": 0, "tn": 0, "fn": 0},
                {"tp": 1, "fp": 0, "tn": 0}, {"tp": 1, "fp": 0, "tn": 0, "fn": 0, "id": "leak"},
                [], "nope", {"tp": True, "fp": 0, "tn": 0, "fn": 0}):
        with pytest.raises(ValueError):
            score_confusion_matrix(bad)
    with pytest.raises(ValueError):
        score_confusion_matrix(demo_data(), min_balanced_accuracy=1.5)

def test_cli_demo_input_json_and_zero_leak_output():
    assert main(["--demo", "--json"]) == 0
    assert main(["--demo", "--min-balanced-accuracy", "0.9"]) == 1
    assert main(["--input", str(HERE / "confusion_matrix_gate_example.json"), "--json"]) == 0
    assert main([]) == 2
    out = subprocess.run([sys.executable, str(HERE / "confusion_matrix_gate.py"), "--demo", "--json"],
                         capture_output=True, text=True)
    assert set(json.loads(out.stdout)) == {"tp", "fp", "tn", "fn", "total", "accuracy",
        "precision", "recall", "specificity", "f1", "balanced_accuracy",
        "min_balanced_accuracy", "passes"}
    assert "leak" not in out.stdout and "text" not in out.stdout

def test_license_is_mit():
    license_text = (HERE / "LICENSE").read_text(encoding="utf-8")
    assert license_text.startswith("MIT License")
    assert "Permission is hereby granted" in license_text
