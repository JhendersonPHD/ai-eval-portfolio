import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metric_dir_lint import lint_metrics, load_metrics, main  # noqa: E402


def test_clean_registry_all_shapes(tmp_path):
    metrics = [{"name": "accuracy", "higher_is_better": True, "unit": "ratio"},
               {"name": "loss", "higher_is_better": False, "unit": "nats", "direction": "lower"}]
    report = lint_metrics(metrics)
    assert report["ok"] and report["n_metrics"] == 2 and report["warnings"] == []
    doc = tmp_path / "registry.json"
    doc.write_text(json.dumps({"metrics": metrics}), encoding="utf-8")
    assert load_metrics(doc) == metrics
    mapping = tmp_path / "mapping.json"
    mapping.write_text(json.dumps({m["name"]: {"higher_is_better": m["higher_is_better"], "unit": "x"}
                                   for m in metrics}), encoding="utf-8")
    assert {m["name"] for m in load_metrics(mapping)} == {"accuracy", "loss"}


def test_missing_and_nonboolean_direction():
    report = lint_metrics([{"name": "ece"}, {"name": "latency", "higher_is_better": 1}])
    kinds = {e["kind"] for e in report["errors"]}
    assert kinds == {"missing_higher_is_better", "non_boolean_higher_is_better"}
    assert report["ok"] is False


def test_duplicate_and_mismatch():
    report = lint_metrics([
        {"name": "accuracy", "higher_is_better": True, "direction": "lower", "unit": "ratio"},
        {"name": "accuracy", "higher_is_better": True, "unit": "ratio"}])
    assert {e["kind"] for e in report["errors"]} == {"direction_mismatch", "duplicate_name"}


def test_main_exit_codes_and_jsonl(tmp_path):
    good = tmp_path / "good.jsonl"
    good.write_text('{"key": "accuracy", "higher_is_better": true, "unit": "ratio"}\n', encoding="utf-8")
    assert main([str(good)]) == 0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([{"name": "ece"}]), encoding="utf-8")
    assert main([str(bad)]) == 1
    assert main([str(tmp_path / "missing.json")]) == 2
    dest = tmp_path / "report.json"
    assert main([str(bad), "--out", str(dest)]) == 1
    assert json.loads(dest.read_text())["errors"][0]["kind"] == "missing_higher_is_better"
