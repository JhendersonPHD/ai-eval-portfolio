import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from eval_run_diff import diff_reports, load_report, main  # noqa: E402

OLD = {"metrics": {"accuracy": 0.80, "latency_ms": {"value": 120, "direction": "lower"}},
       "slices": {"neutral": {"accuracy": 0.90}, "adversarial": {"accuracy": 0.70}}}
NEW = {"metrics": {"accuracy": 0.85, "latency_ms": {"value": 100, "direction": "lower"}, "recall": 0.80},
       "slices": {"neutral": {"accuracy": 0.90}, "adversarial": {"accuracy": 0.65}}}


def _load(doc, tmp_path, name):
    p = tmp_path / name
    p.write_text(json.dumps(doc))
    return load_report(p)


def test_gain_regression_unchanged_and_added(tmp_path):
    om, os_ = _load(OLD, tmp_path, "old.json")
    nm, ns = _load(NEW, tmp_path, "new.json")
    report = diff_reports(om, os_, nm, ns)
    by_name = {r["metric"]: r for r in report["metrics"]}
    assert by_name["accuracy"]["status"] == "gain"
    assert abs(by_name["accuracy"]["delta"] - 0.05) < 1e-9
    assert by_name["latency_ms"]["status"] == "gain"  # lower-better, 120 -> 100
    assert by_name["recall"]["status"] == "added"
    assert report["slices"]["neutral"][0]["status"] == "unchanged"
    assert report["slices"]["adversarial"][0]["status"] == "regression"
    assert report["regressions"] == 1
    assert report["counts"] == {"gain": 2, "added": 1, "unchanged": 1, "regression": 1}


def test_tolerance_and_direction_override(tmp_path):
    om, os_ = _load({"metrics": {"accuracy": 0.80, "latency_ms": 120}}, tmp_path, "o.json")
    nm, ns = _load({"metrics": {"accuracy": 0.805, "latency_ms": 110}}, tmp_path, "n.json")
    report = diff_reports(om, os_, nm, ns, tolerance=0.01)
    assert report["metrics"][0]["status"] == "unchanged"  # accuracy within tolerance
    assert report["metrics"][1]["status"] == "regression"  # default higher-better: 120 -> 110
    report2 = diff_reports(om, os_, nm, ns, directions={"latency_ms": "lower"})
    assert {r["metric"]: r["status"] for r in report2["metrics"]}["latency_ms"] == "gain"


def test_load_validation(tmp_path):
    for bad in ({"metrics": {"x": "high"}}, {"metrics": {"x": {"value": 1, "direction": "up"}}},
                {"slices": {"s": [1]}}, [1]):
        p = tmp_path / "bad.json"
        p.write_text(json.dumps(bad))
        try:
            load_report(p)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_main_exit_codes_and_json(tmp_path, capsys):
    old_p, new_p = tmp_path / "old.json", tmp_path / "new.json"
    old_p.write_text(json.dumps(OLD))
    new_p.write_text(json.dumps(NEW))
    assert main([str(old_p), str(new_p), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["regressions"] == 1
    assert main([str(old_p), str(old_p)]) == 0
    assert "counts:" in capsys.readouterr().out
    assert main([str(old_p), str(new_p), "--direction", "bad"]) == 2
