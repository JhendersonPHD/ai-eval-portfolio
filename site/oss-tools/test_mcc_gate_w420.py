import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcc_gate import demo_data, main, mcc_from_counts, score_mcc  # noqa: E402


def test_counts_values():
    assert mcc_from_counts(38, 12, 10, 40)["mcc"] == 0.5604
    assert mcc_from_counts(10, 0, 0, 10)["mcc"] == 1.0
    assert mcc_from_counts(0, 10, 10, 0)["mcc"] == -1.0


def test_degenerate_margin_is_zero():
    # No predicted positives and no actual positives: denominator 0.
    assert mcc_from_counts(0, 0, 1, 0)["mcc"] == 0.0
    assert mcc_from_counts(0, 0, 0, 5)["mcc"] == 0.0


def test_demo_below_default_floor():
    r = score_mcc(demo_data())
    assert r["mcc"] == 0.5604 and r["passes"] is False
    assert score_mcc(demo_data(), min_mcc=0.5)["passes"] is True


def test_list_sums_before_scoring():
    r = score_mcc([{"tp": 19, "fp": 6, "fn": 5, "tn": 20},
                   {"tp": 19, "fp": 6, "fn": 5, "tn": 20}])
    assert (r["tp"], r["fp"], r["fn"], r["tn"]) == (38, 12, 10, 40)
    assert r["mcc"] == 0.5604


def test_bad_inputs_raise():
    for bad in ({"tp": -1, "fp": 0, "fn": 0}, {"tp": 1.5, "fp": 0, "fn": 0},
                {"fp": 1, "fn": 1}, {"tp": 0, "fp": 0, "fn": 0}, [], "nope"):
        try:
            score_mcc(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    try:
        score_mcc(demo_data(), min_mcc=1.5)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for min_mcc=1.5")


def test_cli_demo_and_input(tmp_path, capsys):
    assert main(["--demo", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["mcc"] == 0.5604 and out["passes"] is False
    p = tmp_path / "agg.json"
    p.write_text(json.dumps({"tp": 9, "fp": 1, "fn": 1, "tn": 9}))
    assert main(["--input", str(p)]) == 0
    assert "MCC=0.8" in capsys.readouterr().out
    assert main(["--input", str(tmp_path / "missing.json")]) == 2
    assert main(["--demo", "--input", str(p)]) == 2
