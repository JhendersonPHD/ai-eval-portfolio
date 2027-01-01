import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from balanced_accuracy_gate import (balanced_accuracy_from_counts,
                                    demo_data, main, score_balanced_accuracy)

def test_counts_values():
    r = balanced_accuracy_from_counts(38, 12, 10, 40)
    assert r == {"tp": 38, "fp": 12, "fn": 10, "tn": 40,
                 "tpr": 0.7917, "tnr": 0.7692, "balanced_accuracy": 0.7804}
    assert balanced_accuracy_from_counts(10, 0, 0, 10)["balanced_accuracy"] == 1.0
    assert balanced_accuracy_from_counts(0, 10, 10, 0)["balanced_accuracy"] == 0.0

def test_zero_denominators_are_zero_not_crash():
    r = balanced_accuracy_from_counts(0, 0, 0, 7)  # no actual positives
    assert r["tpr"] == 0.0 and r["tnr"] == 1.0 and r["balanced_accuracy"] == 0.5

def test_demo_below_default_floor_and_list_sums():
    assert score_balanced_accuracy(demo_data())["passes"] is False
    assert score_balanced_accuracy(demo_data(), min_ba=0.7)["passes"] is True
    halves = [{"tp": 19, "fp": 6, "fn": 5, "tn": 20}] * 2
    assert score_balanced_accuracy(halves)["balanced_accuracy"] == 0.7804

def test_bad_inputs_raise():
    for bad in ({"tp": -1, "fp": 0, "fn": 0, "tn": 1}, {"tp": 1.5, "fp": 0, "fn": 0, "tn": 1},
                {"tp": 1, "fp": 0, "fn": 0}, {"tp": 0, "fp": 0, "fn": 0, "tn": 0},
                {"tp": 1, "fp": 0, "fn": 0, "tn": 1, "id": "x"}, [], "nope"):
        with pytest.raises(ValueError): score_balanced_accuracy(bad)
    with pytest.raises(ValueError): score_balanced_accuracy(demo_data(), min_ba=1.5)

def test_zero_leak_and_license():
    # Fixture is counts only; errors name fields, never values.
    assert set(demo_data()) == {"tp", "fp", "fn", "tn"}
    with pytest.raises(ValueError) as exc:
        score_balanced_accuracy({"tp": -99, "fp": 0, "fn": 0, "tn": 1})
    assert "-99" not in str(exc.value)
    license_text = (Path(__file__).resolve().parent / "LICENSE").read_text()
    assert license_text.startswith("MIT License") and "Jonathon Henderson" in license_text

def test_cli(tmp_path, capsys):
    assert main(["--demo", "--json"]) == 1  # demo 0.7804 < 0.8 floor
    assert json.loads(capsys.readouterr().out)["balanced_accuracy"] == 0.7804
    assert main(["--demo", "--min-ba", "0.7"]) == 0
    p = tmp_path / "counts.json"
    p.write_text(json.dumps({"tp": 10, "fp": 0, "fn": 0, "tn": 10}))
    assert main(["--input", str(p)]) == 0
    assert main([]) == 2
