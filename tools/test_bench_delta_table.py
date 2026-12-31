import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "bdt", pathlib.Path(__file__).parent / "bench_delta_table.py")
BDT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BDT)


def _run(tmp_path, name, tasks):
    path = tmp_path / name
    path.write_text(json.dumps({"run_id": name, "tasks": tasks}))
    return path


def test_compute_deltas_statuses_and_sorting():
    rows = BDT.compute_deltas(
        {"gain": 0.5, "reg": 0.8, "same": 0.5, "only_before": 0.1},
        {"gain": 0.65, "reg": 0.7, "same": 0.5, "only_after": 0.9})
    assert [r["id"] for r in rows] == [
        "reg", "gain", "same", "only_after", "only_before"]
    assert rows[0]["status"] == "regression" and rows[0]["delta"] == pytest.approx(-0.1)
    assert rows[1]["status"] == "gain"
    assert rows[2]["status"] == "unchanged" and rows[2]["delta"] == 0.0
    assert rows[3]["before"] is None and rows[3]["delta"] is None


def test_threshold_and_lower_is_better():
    rows = BDT.compute_deltas({"a": 0.5}, {"a": 0.51}, threshold=0.02)
    assert rows[0]["status"] == "unchanged"
    rows = BDT.compute_deltas({"lat": 10.0}, {"lat": 8.0},
                              lower_is_better=True)
    assert rows[0]["status"] == "gain"
    rows = BDT.compute_deltas({"lat": 10.0}, {"lat": 12.0},
                              lower_is_better=True)
    assert rows[0]["status"] == "regression"


def test_load_run_validation(tmp_path):
    good = _run(tmp_path, "good.json", [{"id": "t1", "score": 1}])
    assert BDT.load_run(good) == ("good.json", {"t1": 1.0})
    bad = _run(tmp_path, "bad.json", [{"id": "t1", "score": "high"}])
    with pytest.raises(ValueError):
        BDT.load_run(bad)


def test_render_markdown_highlights(tmp_path):
    rows = BDT.compute_deltas({"a": 0.5, "b": 0.9}, {"a": 0.65, "b": 0.8})
    report = BDT.render_markdown("base", "cand", rows)
    assert "1 gain(s), 1 regression(s)" in report
    assert "| a | 0.5000 | 0.6500 | **+0.1500 ▲** | gain |" in report
    assert "| b | 0.9000 | 0.8000 | **-0.1000 ▼** | regression |" in report


def test_main_md_json_and_bad_input(tmp_path, capsys):
    before = _run(tmp_path, "base.json", [{"id": "t1", "score": 0.5}])
    after = _run(tmp_path, "cand.json", [{"id": "t1", "score": 0.6}])
    assert BDT.main(["--before", str(before), "--after", str(after)]) == 0
    assert "# Benchmark delta table" in capsys.readouterr().out
    assert BDT.main(["--before", str(before), "--after", str(after),
                     "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["rows"][0]["status"] == "gain"
    assert BDT.main(["--before", str(tmp_path / "nope.json"),
                     "--after", str(after)]) == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
