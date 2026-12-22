#!/usr/bin/env python3
"""Behavior tests for scripts/validate_eval_runs.py (wave 283).

Fixture-driven (tmp_path) behavior tests of the RUN contract: README
presence, non-empty IDs (dirname / study / run_id / schema_version /
JSONL record id), and numeric bounds (seed, n_boot, n_* counters,
headline rate keys, JSONL numerics). No live-census pin — the live
corpus is verified via the CLI, per the wave-283 anti-busywork gate.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "validate_eval_runs_wave283",
    HERE / "scripts" / "validate_eval_runs.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

GOOD_RESULTS = {
    "study": "good-study",
    "run_id": "good-run-001",
    "schema_version": "good/1",
    "seed": 42,
    "n_boot": 200,
    "n_samples": 12,
    "headline": {
        "overall_accuracy": 0.91,
        "total_cases": 60,
        "wilson_95": [0.83, 0.97],
        "best_tau": 0.4,
    },
}
GOOD_RECORDS = [
    {"id": "case_01", "latency_ms": 3.2, "pass": True},
    {"id": "case_02", "latency_ms": 1.1},
]


def _make_run(root: Path, name: str = "good-run", readme: str | None = "# ok\n",
              results: object = None, jsonl: list | None = None) -> Path:
    d = root / name
    d.mkdir(parents=True)
    if readme is not None:
        (d / "README.md").write_text(readme, encoding="utf-8")
    if results is not None:
        (d / "results.json").write_text(json.dumps(results), encoding="utf-8")
    if jsonl is not None:
        raw = d / "raw"
        raw.mkdir()
        (raw / "cases.jsonl").write_text(
            "\n".join(json.dumps(r) for r in jsonl) + "\n", encoding="utf-8")
    return d


def _rules(violations):
    return [v["rule"] for v in violations]


# --- happy path ----------------------------------------------------------

def test_clean_run_passes(tmp_path):
    _make_run(tmp_path, results=GOOD_RESULTS, jsonl=GOOD_RECORDS)
    violations, n = mod.validate_runs(tmp_path)
    assert (violations, n) == ([], 1)
    assert mod.main(["--runs", str(tmp_path)]) == 0


def test_blank_jsonl_lines_ignored(tmp_path):
    d = _make_run(tmp_path, results=GOOD_RESULTS)
    (d / "raw").mkdir()
    (d / "raw" / "cases.jsonl").write_text(
        '{"id": "a"}\n\n   \n{"id": "b"}\n', encoding="utf-8")
    violations, _ = mod.validate_runs(tmp_path)
    assert violations == []


# --- README presence -----------------------------------------------------

def test_missing_readme_flagged(tmp_path):
    _make_run(tmp_path, readme=None, results=GOOD_RESULTS)
    violations, _ = mod.validate_runs(tmp_path)
    assert _rules(violations) == ["readme-missing"]


def test_empty_readme_flagged(tmp_path):
    _make_run(tmp_path, readme="   \n", results=GOOD_RESULTS)
    violations, _ = mod.validate_runs(tmp_path)
    assert _rules(violations) == ["readme-empty"]


# --- results.json structure ----------------------------------------------

def test_missing_results_flagged(tmp_path):
    _make_run(tmp_path, results=None)
    violations, _ = mod.validate_runs(tmp_path)
    assert _rules(violations) == ["results-missing"]


def test_unparseable_results_flagged(tmp_path):
    d = _make_run(tmp_path, results=None)
    (d / "results.json").write_text("{not json", encoding="utf-8")
    violations, _ = mod.validate_runs(tmp_path)
    assert _rules(violations) == ["results-unparseable"]


def test_results_not_object_flagged(tmp_path):
    _make_run(tmp_path, results=[1, 2, 3])
    violations, _ = mod.validate_runs(tmp_path)
    assert _rules(violations) == ["results-not-object"]


# --- non-empty IDs --------------------------------------------------------

@pytest.mark.parametrize("key,value,rule", [
    ("study", "", "id-empty"),
    ("run_id", "", "id-empty"),
    ("schema_version", "  ", "schema-version-bad"),
    ("schema_version", 0, "schema-version-bad"),
    ("schema_version", 1.5, "schema-version-bad"),
    ("run_id", 7, "id-not-string"),
    ("study", ["x"], "id-not-string"),
])
def test_bad_ids_flagged(tmp_path, key, value, rule):
    results = dict(GOOD_RESULTS)
    results[key] = value
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert rule in _rules(violations)
    hit = [v for v in violations if v["rule"] == rule][0]
    assert f"results.json:{key}" == hit["path"]


def test_optional_id_keys_may_be_absent(tmp_path):
    results = {k: v for k, v in GOOD_RESULTS.items()
               if k not in ("study", "run_id", "schema_version")}
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert violations == []


def test_nonkebab_dirname_flagged(tmp_path):
    _make_run(tmp_path, name="Bad_Run", results=GOOD_RESULTS)
    violations, _ = mod.validate_runs(tmp_path)
    assert "dirname-not-kebab" in _rules(violations)


def test_hidden_dirs_excluded(tmp_path):
    _make_run(tmp_path, results=GOOD_RESULTS)
    (tmp_path / ".deepeval").mkdir()  # empty hidden dir: not a run
    violations, n = mod.validate_runs(tmp_path)
    assert (violations, n) == ([], 1)


# --- numeric bounds --------------------------------------------------------

@pytest.mark.parametrize("seed,ok", [(-1, False), (True, False), (0, True), (42, True)])
def test_seed_bounds(tmp_path, seed, ok):
    results = dict(GOOD_RESULTS)
    results["seed"] = seed
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert ("seed-bad" in _rules(violations)) is not ok


@pytest.mark.parametrize("n_boot,ok", [(0, True), (-1, False), (-5, False), (1, True), (200, True)])
def test_n_boot_bounds(tmp_path, n_boot, ok):
    results = dict(GOOD_RESULTS)
    results["n_boot"] = n_boot
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert ("n-boot-bad" in _rules(violations)) is not ok


def test_other_n_counter_negative_flagged(tmp_path):
    results = dict(GOOD_RESULTS)
    results["n_samples"] = -3
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert "n-bound-bad" in _rules(violations)


def test_headline_rate_out_of_bounds(tmp_path):
    results = dict(GOOD_RESULTS)
    results["headline"] = {"overall_accuracy": 1.4, "total_cases": 60}
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    hit = [v for v in violations if v["rule"] == "headline-rate-out-of-bounds"]
    assert len(hit) == 1 and hit[0]["path"] == "results.json:headline.overall_accuracy"


def test_headline_wilson_interval_bounds(tmp_path):
    results = dict(GOOD_RESULTS)
    results["headline"] = {"wilson_95": [1.2, 0.9]}
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert "headline-rate-out-of-bounds" in _rules(violations)


def test_headline_negative_count_flagged(tmp_path):
    results = dict(GOOD_RESULTS)
    results["headline"] = {"total_cases": -2}
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert "headline-count-negative" in _rules(violations)


def test_headline_nonfinite_flagged(tmp_path):
    results = dict(GOOD_RESULTS)
    results["headline"] = {"overall_accuracy": float("inf")}
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert "headline-not-finite" in _rules(violations)


def test_non_rate_float_not_bounds_checked(tmp_path):
    # best_tau is a threshold, not a rate: 42.0 stays legal (finite only).
    results = dict(GOOD_RESULTS)
    results["headline"] = {"best_tau": 42.0}
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert violations == []


# --- JSONL record contract -------------------------------------------------

def test_jsonl_unparseable_line_flagged(tmp_path):
    d = _make_run(tmp_path, results=GOOD_RESULTS)
    (d / "raw").mkdir()
    (d / "raw" / "cases.jsonl").write_text(
        '{"id": "a"}\n{oops\n', encoding="utf-8")
    violations, _ = mod.validate_runs(tmp_path)
    hit = [v for v in violations if v["rule"] == "jsonl-unparseable"]
    assert len(hit) == 1 and hit[0]["path"] == "cases.jsonl:2"


def test_jsonl_non_object_line_flagged(tmp_path):
    d = _make_run(tmp_path, results=GOOD_RESULTS)
    (d / "raw").mkdir()
    (d / "raw" / "cases.jsonl").write_text("[1, 2]\n", encoding="utf-8")
    violations, _ = mod.validate_runs(tmp_path)
    assert "jsonl-not-object" in _rules(violations)


def test_jsonl_empty_id_flagged(tmp_path):
    _make_run(tmp_path, results=GOOD_RESULTS, jsonl=[{"id": "  "}])
    violations, _ = mod.validate_runs(tmp_path)
    assert "record-id-empty" in _rules(violations)


def test_jsonl_duplicate_id_flagged(tmp_path):
    _make_run(tmp_path, results=GOOD_RESULTS,
              jsonl=[{"id": "dup"}, {"id": "dup"}])
    violations, _ = mod.validate_runs(tmp_path)
    hit = [v for v in violations if v["rule"] == "duplicate-record-id"]
    assert len(hit) == 1 and "line 1" in hit[0]["detail"]


def test_jsonl_negative_latency_flagged(tmp_path):
    _make_run(tmp_path, results=GOOD_RESULTS,
              jsonl=[{"id": "a", "latency_ms": -5.0}])
    violations, _ = mod.validate_runs(tmp_path)
    assert "record-latency-negative" in _rules(violations)


# --- CLI contract -----------------------------------------------------------

def test_cli_json_output(tmp_path):
    _make_run(tmp_path, readme=None, results=GOOD_RESULTS)
    rc = mod.main(["--runs", str(tmp_path), "--json"])
    assert rc == 2  # violations present


def test_cli_missing_runs_root_rc1(tmp_path, capsys):
    rc = mod.main(["--runs", str(tmp_path / "nope")])
    assert rc == 1
    assert "runs root not found" in capsys.readouterr().err


def test_cli_deterministic(tmp_path):
    _make_run(tmp_path, name="b-run", readme=None, results={"seed": -1})
    _make_run(tmp_path, name="a-run", results=GOOD_RESULTS,
              jsonl=[{"id": "x"}, {"id": "x"}])
    first, _ = mod.validate_runs(tmp_path)
    second, _ = mod.validate_runs(tmp_path)
    assert first == second
    assert [v["run"] for v in first] == sorted(v["run"] for v in first)


# --- wave-283 live-census rule refinements ---------------------------------

def test_schema_version_positive_int_ok(tmp_path):
    results = dict(GOOD_RESULTS)
    results["schema_version"] = 1
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert violations == []


def test_seed_null_with_seed_policy_ok(tmp_path):
    results = dict(GOOD_RESULTS)
    results["seed"] = None
    results["seed_policy"] = "deterministic-input-replay"
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert violations == []


def test_seed_null_without_policy_bad(tmp_path):
    results = dict(GOOD_RESULTS)
    results["seed"] = None
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert "seed-bad" in _rules(violations)


def test_pp_delta_in_bounds(tmp_path):
    results = dict(GOOD_RESULTS)
    results["headline"] = {"hit_rate_gain_pp": 54.16, "recall_gain_pp": -50.0}
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    assert violations == []


def test_pp_delta_out_of_bounds(tmp_path):
    results = dict(GOOD_RESULTS)
    results["headline"] = {"hit_rate_gain_pp": 150.0}
    _make_run(tmp_path, results=results)
    violations, _ = mod.validate_runs(tmp_path)
    hit = [v for v in violations if v["rule"] == "headline-pp-out-of-bounds"]
    assert len(hit) == 1
