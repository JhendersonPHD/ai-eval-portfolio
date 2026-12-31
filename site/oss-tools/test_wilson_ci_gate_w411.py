import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wilson_ci_gate import demo_data, main, score_wilson, wilson_interval  # noqa: E402


def test_interval_values():
    lower, upper = wilson_interval(42, 50)
    assert round(lower, 4) == 0.7149
    assert round(upper, 4) == 0.9166
    assert wilson_interval(0, 10)[0] == 0.0
    assert wilson_interval(10, 10)[1] == 1.0


def test_demo_passes_barely():
    r = score_wilson(demo_data())
    assert r["lower"] == 0.7149 and r["passes"] is True
    assert score_wilson(demo_data(), min_lower=0.8)["passes"] is False


def test_list_aggregates_sum():
    r = score_wilson([{"correct": 21, "total": 25}, {"correct": 21, "total": 25}])
    assert r["correct"] == 42 and r["total"] == 50 and r["lower"] == 0.7149


def test_bad_inputs_raise():
    for bad in ({"correct": 6, "total": 5}, {"correct": 1, "total": 0},
                {"correct": 1.5, "total": 5}, {"total": 5}, []):
        try:
            score_wilson(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_cli_demo_and_input(tmp_path, capsys):
    assert main(["--demo", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["lower"] == 0.7149
    p = tmp_path / "agg.json"
    p.write_text(json.dumps({"correct": 1, "total": 10}))
    assert main(["--input", str(p)]) == 1
    assert "Wilson CI" in capsys.readouterr().out
    assert main(["--input", str(tmp_path / "missing.json")]) == 2
