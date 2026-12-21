#!/usr/bin/env python3
"""test_check_benchmark_schema_pins.py — wave-176 living pins for
scripts/check_benchmark_schema.py (queue head wt4_cua_grounding_v2-w2415-1).

Pins the contract: runs/*/results.json targeting (hidden-dir skip,
--exclude law), the units law (time-like keys need unit/ratio suffix or a
top-level units-map entry), container inheritance (percentile dicts need no
per-child suffix), the confidence-interval laws (ci_inverted, ci_bounds with
stem + unit-suffixed value candidates, ci_non_numeric), non-negative timings
(negative_timing, negative_units, non_finite), not_object / parse_error
kinds, deterministic (file, kind, path, detail) sort, --json reporter shape,
exit-code law 0/2/1, and the live portfolio runs census (guarded).
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parent
SCRIPT = REPO / "scripts" / "check_benchmark_schema.py"

_spec = importlib.util.spec_from_file_location("check_benchmark_schema", SCRIPT)
cbs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cbs)

CLEAN = {"study": "demo", "headline": {"accuracy": 0.9, "latency_ms": 12.5,
                                       "n_cases": 10}}


def _mk(tmp_path: Path, run_names_docs, name="runs"):
    """Create <tmp>/<name>/<run>/results.json for each (run_name, doc)."""
    root = tmp_path / name
    for run_name, doc in run_names_docs:
        d = root / run_name
        d.mkdir(parents=True, exist_ok=True)
        (d / "results.json").write_text(json.dumps(doc), encoding="utf-8")
    return root


def _kinds(vios):
    return sorted({v["kind"] for v in vios})


# --- t1: iter_targets law ---------------------------------------------------
def test_t1_iter_targets_sorted_hidden_skipped(tmp_path):
    root = _mk(tmp_path, [("b-run", CLEAN), ("a-run", CLEAN)])
    (root / ".hidden").mkdir()
    (root / ".hidden" / "results.json").write_text("{}")
    (root / "empty-run").mkdir()
    got = [p.parent.name for p in cbs.iter_targets(root, [])]
    assert got == ["a-run", "b-run"], got


def test_t2_iter_targets_exclude(tmp_path):
    root = _mk(tmp_path, [("bad-one", CLEAN), ("good-one", CLEAN)])
    got = [p.parent.name for p in cbs.iter_targets(root, ["bad-*"])]
    assert got == ["good-one"], got


# --- t3: units law ----------------------------------------------------------
def test_t3_missing_units_bare_time_key():
    vios = cbs.check_document({"latency": 5.0, "ttft_p95": 3.0,
                               "response_time": 2.0,
                               "queue_depth": 3, "decode_tps": 5.0,
                               "raw_response": "text",
                               "fifo_queue_not_lexicographic": True,
                               "decode_notes": None}, {})
    assert _kinds(vios) == ["missing_units"]
    paths = sorted(v["path"] for v in vios)
    assert paths == ["$.latency", "$.response_time", "$.ttft_p95"], paths


def test_t4_unit_and_ratio_suffixes_ok():
    doc = {"latency_ms": 1.0, "gen_ttft_s": 2.0, "wall_seconds": 3.0,
           "tpot_min": 4.0, "ttft_p95_growth_x": 1.2, "drift_pp": -0.5,
           "accuracy_ratio": 0.5, "extract_wall_s_cached_run": 1.5,
           "engine_prefill_chunks_capped_total": 7}
    assert cbs.check_document(doc, {}) == []


def test_t5_units_map_satisfies():
    doc = {"units": {"latency": "ms"}, "latency": 5.0}
    assert cbs.check_document(doc, doc["units"]) == []
    doc2 = {"latency": 5.0}
    assert _kinds(cbs.check_document(doc2, {})) == ["missing_units"]


def test_t6_container_inherits_no_child_suffix():
    doc = {"latency_percentiles_ms": {"p50": 1.0, "p95": 2.0, "max": -1.0}}
    vios = cbs.check_document(doc, {})
    assert _kinds(vios) == ["negative_timing"]
    assert vios[0]["path"] == "$.latency_percentiles_ms.max"


def test_t7_list_under_time_container():
    doc = {"latencies_ms": [-1.0, 2.0, float("inf")]}
    assert _kinds(cbs.check_document(doc, {})) == ["negative_timing", "non_finite"]


# --- t8: CI laws ------------------------------------------------------------
def test_t8_ci_inverted():
    vios = cbs.check_document({"ci_low": 5.0, "ci_high": 1.0}, {})
    assert _kinds(vios) == ["ci_inverted"]
    assert vios[0]["path"] == "$.ci_low"


def test_t9_ci_bounds_stem_value():
    doc = {"mean_wall": 10.0, "mean_wall_ci_low": 1.0, "mean_wall_ci_high": 3.0}
    vios = cbs.check_document(doc, {})
    assert _kinds(vios) == ["ci_bounds", "missing_units"]
    assert [v["path"] for v in vios if v["kind"] == "ci_bounds"] == ["$.mean_wall"]


def test_t10_ci_bounds_unit_suffix_candidate():
    doc = {"mean_wall_ms": 10.0, "mean_wall_ci_low": 1.0,
           "mean_wall_ci_high": 3.0}
    vios = cbs.check_document(doc, {})
    assert _kinds(vios) == ["ci_bounds"]
    assert vios[0]["path"] == "$.mean_wall_ms"


def test_t11_ci_clean_and_non_numeric():
    doc = {"m": 2.0, "m_ci_low": 1.0, "m_ci_high": 3.0}
    assert cbs.check_document(doc, {}) == []
    vios = cbs.check_document({"ci_low": "x", "ci_high": 2.0}, {})
    assert _kinds(vios) == ["ci_non_numeric"]


def test_t12_ci_inside_headline_subtree():
    doc = {"headline": {"wall_ms": 9.0, "wall_ci_low": 1.0, "wall_ci_high": 2.0}}
    vios = cbs.check_document(doc, {})
    assert _kinds(vios) == ["ci_bounds"]
    assert vios[0]["path"] == "$.headline.wall_ms"


# --- t13: non-negative timings / counters ------------------------------------
def test_t13_negative_timing_and_units():
    doc = {"ttft_ms": -0.5, "budget_units": -1, "cost_units": 3.0}
    vios = cbs.check_document(doc, {})
    assert _kinds(vios) == ["negative_timing", "negative_units"]
    paths = sorted(v["path"] for v in vios)
    assert paths == ["$.budget_units", "$.ttft_ms"], paths


def test_t14_non_finite():
    vios = cbs.check_document({"latency_ms": math.nan, "accuracy": math.inf}, {})
    assert _kinds(vios) == ["non_finite"]
    assert sorted(v["path"] for v in vios) == ["$.accuracy", "$.latency_ms"]


# --- t15: structural kinds + rc law ------------------------------------------
def test_t15_not_object_and_parse_error(tmp_path):
    root = _mk(tmp_path, [("list-doc", [1, 2])])
    (root / "broken").mkdir()
    (root / "broken" / "results.json").write_text("{oops")
    n, vios = cbs.scan(sorted(root.glob("*/results.json")))
    assert n == 2
    assert _kinds(vios) == ["not_object", "parse_error"]
    assert cbs.main([str(root)]) == 2


def test_t16_rc_law_clean_and_missing(tmp_path):
    root = _mk(tmp_path, [("clean-run", CLEAN)])
    assert cbs.main([str(root)]) == 0
    assert cbs.main([str(tmp_path / "nope.json")]) == 1
    assert cbs.main([]) == 1 or cbs.main([str(REPO / "runs")]) in (0, 2)


# --- t17: json reporter shape + determinism ----------------------------------
def test_t17_json_reporter_and_sort(tmp_path, capsys):
    root = _mk(tmp_path, [("z-run", {"latency": 1.0}), ("a-run", CLEAN)])
    assert cbs.main([str(root), "--json"]) == 2
    rep = json.loads(capsys.readouterr().out)
    assert rep["files"] == 2 and rep["violations"] == 1
    assert rep["by_kind"] == {"missing_units": 1}
    assert rep["items"][0]["kind"] == "missing_units"
    files = [v["file"] for v in rep["items"]]
    assert files == sorted(files)
    assert all(set(v) == {"file", "kind", "path", "detail"} for v in rep["items"])


def test_t18_human_reporter_summary_line(tmp_path, capsys):
    root = _mk(tmp_path, [("bad-run", {"ttft_ms": -2.0})])
    assert cbs.main([str(root)]) == 2
    out = capsys.readouterr().out
    assert "negative_timing" in out
    assert "scanned 1 file(s): 1 violation(s) [negative_timing=1]" in out


# --- t19: guarded live census -------------------------------------------------
def test_t19_live_runs_census():
    runs = REPO / "runs"
    if not runs.is_dir():
        return
    expected = sum(1 for p in runs.iterdir()
                   if p.is_dir() and not p.name.startswith(".")
                   and (p / "results.json").is_file())
    n, vios = cbs.scan(cbs.iter_targets(runs, []), REPO)
    assert n == expected, (n, expected)
    assert set(_kinds(vios)) <= set(cbs.KNOWN_KINDS)
    for v in vios:
        assert (REPO / v["file"]).is_file(), v
