import json
import subprocess
import sys
from pathlib import Path

from tools.benchmark_diff_html_cli import (
    InputError, diff_runs, load_run, render_html,
)

CLI = Path(__file__).with_name("benchmark_diff_html_cli.py")
BASE = {"metrics": {"accuracy": 0.84, "latency_ms": {"value": 120, "direction": "lower"}},
        "slices": {"hard": {"accuracy": 0.70}}}
CAND = {"metrics": {"accuracy": 0.90, "latency_ms": {"value": 90, "direction": "lower"},
                    "new_metric": 1.5},
        "slices": {"hard": {"accuracy": 0.65}, "easy": {"accuracy": 0.99}}}


def _write(tmp_path, name, doc):
    path = tmp_path / name
    path.write_text(json.dumps(doc))
    return path


def test_diff_classifies_direction_added_removed_and_slices(tmp_path):
    old_m, old_s = load_run(_write(tmp_path, "base.json", BASE))
    new_m, new_s = load_run(_write(tmp_path, "cand.json", CAND))
    diff = diff_runs(old_m, old_s, new_m, new_s)
    by_name = {r["metric"]: r for r in diff["metrics"]}
    assert by_name["accuracy"] == {"metric": "accuracy", "status": "gain", "old": 0.84,
                                   "new": 0.90, "delta": 0.90 - 0.84, "direction": "higher"}
    # lower-is-better: 120 -> 90 is a gain, not a regression
    assert by_name["latency_ms"]["status"] == "gain" and by_name["latency_ms"]["delta"] == -30.0
    assert by_name["new_metric"]["status"] == "added" and by_name["new_metric"]["old"] is None
    assert diff["slices"]["hard"][0]["status"] == "regression"
    assert diff["slices"]["easy"][0]["status"] == "added"
    assert diff["counts"] == {"gain": 2, "regression": 1, "unchanged": 0, "added": 2, "removed": 0}
    assert diff["regressions"] == 1


def test_flat_and_results_shapes_and_tolerance(tmp_path):
    flat = _write(tmp_path, "flat.json", {"accuracy": 0.5, "note": "ignore", "latency_ms": 100})
    results = _write(tmp_path, "res.json", {"results": [
        {"metric": "accuracy", "value": 0.5 + 1e-9}, {"name": "latency_ms", "value": 100}]})
    diff = diff_runs(*load_run(flat), *load_run(results), tolerance=1e-6)
    assert {r["status"] for r in diff["metrics"]} == {"unchanged"}
    assert diff["regressions"] == 0


def test_direction_override_and_higher_is_better(tmp_path):
    base = _write(tmp_path, "b.json", {"metrics": {"cost": {"value": 5, "higher_is_better": False}}})
    cand = _write(tmp_path, "c.json", {"metrics": {"cost": 6}})
    assert diff_runs(*load_run(base), *load_run(cand))["metrics"][0]["status"] == "regression"
    assert diff_runs(*load_run(base), *load_run(cand),
                     directions={"cost": "higher"})["metrics"][0]["status"] == "gain"


def test_render_color_coded_escaped_standalone(tmp_path):
    diff = diff_runs(*load_run(_write(tmp_path, "b.json", BASE)),
                     *load_run(_write(tmp_path, "c.json", CAND)))
    page = render_html(diff, "base<run>", "cand", title="Diff <b>")
    assert '<tr class="gain">' in page and '<tr class="regression">' in page
    assert '<tr class="added">' in page and "base&lt;run&gt;" in page and "<b>" not in page.split("<title>")[1].split("</title>")[0]
    assert "http://" not in page and "<link" not in page and "src=" not in page
    assert "<caption>Slice: hard</caption>" in page
    assert "+0.0600" in page and "-30.00" in page and "—" in page


def test_validation_errors(tmp_path):
    bad = _write(tmp_path, "bad.json", {"metrics": {"accuracy": "high"}})
    try:
        load_run(bad)
        assert False, "expected InputError"
    except InputError:
        pass
    for doc in ([1, 2], {"metrics": {}}, {"metrics": {"m": {"value": 1, "direction": "sideways"}}}):
        try:
            load_run(_write(tmp_path, "x.json", doc))
            assert doc == {"metrics": {}}, doc  # empty metrics dict is valid (no rows)
        except InputError:
            pass


def test_cli_out_json_and_exit_codes(tmp_path):
    base = _write(tmp_path, "base.json", BASE)
    cand = _write(tmp_path, "cand.json", CAND)
    out = tmp_path / "diff.html"
    r = subprocess.run([sys.executable, str(CLI), str(base), str(cand), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and out.read_text().startswith("<!DOCTYPE html>")
    r = subprocess.run([sys.executable, str(CLI), str(base), str(cand), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and json.loads(r.stdout)["regressions"] == 1
    r = subprocess.run([sys.executable, str(CLI), str(base), str(base)], capture_output=True, text=True)
    assert r.returncode == 0 and '<tr class="unchanged">' in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(base), str(tmp_path / "missing.json")],
                       capture_output=True, text=True)
    assert r.returncode == 2
