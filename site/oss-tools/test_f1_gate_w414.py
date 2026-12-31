import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1_gate import demo_data, f1_from_counts, main, score_f1  # noqa: E402


def test_counts_values():
    r = f1_from_counts(38, 12, 10, 40)
    assert r == {"tp": 38, "fp": 12, "fn": 10, "tn": 40,
                 "precision": 0.76, "recall": 0.7917, "f1": 0.7755}
    assert f1_from_counts(10, 0, 0)["f1"] == 1.0
    assert f1_from_counts(0, 5, 5)["f1"] == 0.0


def test_zero_denominators_are_zero_not_crash():
    # No positives predicted and none present: P and R undefined -> 0.0.
    r = f1_from_counts(0, 0, 0, 7)
    assert r["precision"] == 0.0 and r["recall"] == 0.0 and r["f1"] == 0.0


def test_demo_below_default_floor():
    r = score_f1(demo_data())
    assert r["f1"] == 0.7755 and r["passes"] is False
    assert score_f1(demo_data(), min_f1=0.7)["passes"] is True


def test_list_sums_before_scoring():
    # Two halves sum to the demo aggregate exactly (not a per-row average).
    r = score_f1([{"tp": 19, "fp": 6, "fn": 5, "tn": 20},
                  {"tp": 19, "fp": 6, "fn": 5, "tn": 20}])
    assert (r["tp"], r["fp"], r["fn"], r["tn"]) == (38, 12, 10, 40)
    assert r["f1"] == 0.7755


def test_bad_inputs_raise():
    for bad in ({"tp": -1, "fp": 0, "fn": 0}, {"tp": 1.5, "fp": 0, "fn": 0},
                {"fp": 1, "fn": 1}, {"tp": 0, "fp": 0, "fn": 0}, [], "nope"):
        try:
            score_f1(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    try:
        score_f1(demo_data(), min_f1=1.5)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for min_f1=1.5")


def test_cli_demo_and_input(tmp_path, capsys):
    assert main(["--demo", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["f1"] == 0.7755 and out["passes"] is False
    p = tmp_path / "agg.json"
    p.write_text(json.dumps({"tp": 9, "fp": 1, "fn": 1}))
    assert main(["--input", str(p)]) == 0
    assert "F1=0.9" in capsys.readouterr().out
    assert main(["--input", str(tmp_path / "missing.json")]) == 2
    assert main(["--demo", "--input", str(p)]) == 2
