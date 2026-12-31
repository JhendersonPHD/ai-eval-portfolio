import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from model_card_diff import diff_cards, load_card, main  # noqa: E402

OLD = {"name": "eval-model", "version": "1.0",
       "metrics": {"accuracy": 0.80, "latency_ms": {"value": 120, "unit": "ms"}, "cost": 1.0},
       "limitations": ["small sample", "no multilingual"]}
NEW = {"name": "eval-model", "version": "1.1",
       "metrics": {"accuracy": 0.90, "latency_ms": {"value": 100, "unit": "ms"}, "recall": 0.85},
       "limitations": ["no multilingual", "single GPU"]}


def test_diff_metrics_and_limitations():
    report = diff_cards(OLD, NEW)
    assert report["identity"] == {"version": {"old": "1.0", "new": "1.1"}}
    by_name = {m["metric"]: m for m in report["metrics"]}
    assert by_name["accuracy"]["delta"] == pytest.approx(0.10)
    assert by_name["accuracy"]["pct_change"] == pytest.approx(12.5)
    assert by_name["latency_ms"]["delta"] == -20
    assert by_name["cost"]["status"] == "removed"
    assert by_name["recall"]["status"] == "added"
    assert report["limitations_added"] == ["single GPU"]
    assert report["limitations_removed"] == ["small sample"]
    assert report["identical"] is False


def test_identical_and_tolerance_and_zero_old():
    assert diff_cards(OLD, dict(OLD))["identical"] is True
    near = diff_cards(OLD, {**OLD, "metrics": {**OLD["metrics"], "accuracy": 0.801}},
                      tolerance=0.01)
    assert near["metrics"][0]["status"] == "unchanged" and near["identical"] is True
    zero = diff_cards({"metrics": {"x": 0}}, {"metrics": {"x": 5}})
    assert zero["metrics"][0]["pct_change"] is None and zero["metrics"][0]["delta"] == 5


def test_load_card_validation(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(OLD))
    assert load_card(good)["version"] == "1.0"
    for bad_doc in ({"metrics": {"x": True}}, {"metrics": {"x": "high"}},
                    {"limitations": ["ok", ""]}, [1, 2]):
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps(bad_doc))
        try:
            load_card(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad_doc}")


def test_main_json_and_text(tmp_path, capsys):
    old_p, new_p = tmp_path / "old.json", tmp_path / "new.json"
    old_p.write_text(json.dumps(OLD))
    new_p.write_text(json.dumps(NEW))
    assert main([str(old_p), str(new_p), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["limitations_added"] == ["single GPU"]
    assert main([str(old_p), str(old_p)]) == 0
    assert "identical" in capsys.readouterr().out
    assert main([str(old_p), str(tmp_path / "missing.json")]) == 2
