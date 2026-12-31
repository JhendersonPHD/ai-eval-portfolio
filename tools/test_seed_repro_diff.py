import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from seed_repro_diff import DiffError, diff_rows, load_jsonl, main  # noqa: E402


def _write(tmp_path, name, rows):
    path = tmp_path / name
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def test_identical_and_tolerance(tmp_path):
    a = _write(tmp_path, "a.jsonl", [{"item_id": "x1", "score": 0.90, "verdict": "SAME"}])
    b = _write(tmp_path, "b.jsonl", [{"item_id": "x1", "score": 0.90000001, "verdict": "SAME"}])
    assert main([str(a), str(b), "--abs-tol", "1e-6"]) == 0
    assert main([str(a), str(b)]) == 1  # default 1e-9: 1e-8 diff exceeds tolerance
    report = diff_rows(load_jsonl(a), load_jsonl(b), abs_tol=1e-6)
    assert report["identical"] and report["fields"]["score"]["within_tol"] == 1
    assert report["fields"]["score"]["max_abs_diff"] == pytest.approx(1e-8, abs=1e-12)


def test_differ_and_missing_fields(tmp_path):
    a = _write(tmp_path, "a.jsonl", [{"item_id": "x1", "score": 1, "extra": "y"}])
    b = _write(tmp_path, "b.jsonl", [{"item_id": "x1", "score": 2}])
    report = diff_rows(load_jsonl(a), load_jsonl(b))
    assert not report["identical"]
    assert report["fields"]["score"]["differ"] == 1
    assert report["fields"]["extra"]["missing"] == 1
    assert [d["status"] for d in report["row_diffs"]] == ["missing", "differ"]


def test_added_removed_rows_and_fields_filter(tmp_path):
    a = _write(tmp_path, "a.jsonl", [{"item_id": "x1", "score": 1, "latency_s": 9.9}])
    b = _write(tmp_path, "b.jsonl", [{"item_id": "x2", "score": 1, "latency_s": 1.0}])
    report = diff_rows(load_jsonl(a), load_jsonl(b), fields=["score"], ignore=[])
    assert {(d["key"], d["kind"]) for d in report["row_diffs"]} == {
        ("x1", "removed"), ("x2", "added")}
    assert "latency_s" not in report["fields"]


def test_duplicate_key_and_bad_json(tmp_path):
    dup = _write(tmp_path, "dup.jsonl", [{"item_id": "x1"}, {"item_id": "x1"}])
    with pytest.raises(DiffError, match="duplicate"):
        load_jsonl(dup)
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json\n")
    with pytest.raises(DiffError, match="bad JSON"):
        load_jsonl(bad)
    assert main([str(bad), str(dup)]) == 2


def test_line_index_fallback_and_json_output(tmp_path, capsys):
    a = _write(tmp_path, "a.jsonl", [{"score": 1}])
    b = _write(tmp_path, "b.jsonl", [{"score": 1}])
    assert main([str(a), str(b), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["identical"] and report["rows_a"] == 1
