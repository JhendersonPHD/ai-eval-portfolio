#!/usr/bin/env python3
"""Behavior tests for scripts/diff_eval_results.py (wave 291).

tmp_path fixture-driven behavior tests of the results.json diff contract:
dot-path numeric-leaf flattening (lists/bools excluded, int→float),
improved/regressed/same statuses for both directions, the
keyword-heuristic direction law, exact-path overrides + the
higher-wins conflict law, tolerance, added/removed (never regressions),
rc 0/2/1, human output, --json payload with study echo, deterministic
sort, read-only pin. Importlib unique-spec convention per
test_validate_eval_runs.py; no sys.path binding. NO live-census pin —
the live corpus is verified via the CLI (anti-busywork gate).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "diff_eval_results_wave291",
    HERE / "scripts" / "diff_eval_results.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

diff_metrics = mod.diff_metrics
numeric_leaves = mod.numeric_leaves
main = mod.main


def mk(root: Path, name: str, doc: dict) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


OLD = {"study": "s1", "headline": {"grounding_accuracy": 0.8, "drift_rate": 0.2}}
NEW = {"study": "s1", "headline": {"grounding_accuracy": 0.9, "drift_rate": 0.1}}


def rows(doc_old, doc_new, **kw):
    return {m["key"]: m for m in diff_metrics(doc_old, doc_new, **kw)}


# --- numeric_leaves ------------------------------------------------------


def test_numeric_leaves_flattens_dot_paths():
    d = {"a": {"b": 1, "c": [2, 3], "d": 2.5}}
    assert numeric_leaves(d) == {"a.b": 1.0, "a.d": 2.5}


def test_numeric_leaves_excludes_bools_and_top_scalars():
    assert numeric_leaves({"flag": True, "n": 3, "s": "x", "z": None}) == {"n": 3.0}


def test_numeric_leaves_empty_dict():
    assert numeric_leaves({"a": {}, "b": []}) == {}


# --- statuses & directions ------------------------------------------------


def test_same_when_identical():
    r = rows(OLD, OLD)
    assert all(m["status"] == "same" and m["delta"] == 0.0 for m in r.values())


def test_improved_and_regressed_higher_is_better():
    r = rows(OLD, NEW)
    assert r["headline.grounding_accuracy"]["status"] == "improved"
    assert r["headline.grounding_accuracy"]["delta"] == pytest.approx(0.1)
    r2 = rows(NEW, OLD)
    assert r2["headline.grounding_accuracy"]["status"] == "regressed"


def test_keyword_heuristic_lower_is_better():
    # drift_rate → lower-is-better by the keyword law; both moves flip
    r = rows(OLD, NEW)
    assert r["headline.drift_rate"]["direction"] == "lower"
    assert r["headline.drift_rate"]["status"] == "improved"
    assert rows(NEW, OLD)["headline.drift_rate"]["status"] == "regressed"


@pytest.mark.parametrize(
    "leaf", ["loss", "coord_error_rate", "median_latency_ms", "mae",
             "token_cost", "wrong_element", "missed_cases", "overhead_tokens"]
)
def test_lower_better_keywords(leaf):
    d = rows({"headline": {leaf: 2.0}}, {"headline": {leaf: 1.0}})
    key = [k for k in d if k.endswith(leaf)][0]
    assert d[key]["direction"] == "lower" and d[key]["status"] == "improved"


def test_exact_path_overrides_and_higher_wins_conflict():
    d = rows(
        {"m": {"accuracy": 0.5}}, {"m": {"accuracy": 0.4}},
        lower=["m.accuracy"],
    )
    assert d["m.accuracy"]["direction"] == "lower"
    assert d["m.accuracy"]["status"] == "improved"  # decrease under lower law
    d2 = rows(
        {"m": {"accuracy": 0.5}}, {"m": {"accuracy": 0.4}},
        lower=["m.accuracy"], higher=["m.accuracy"],
    )
    assert d2["m.accuracy"]["direction"] == "higher"  # higher wins, pinned
    assert d2["m.accuracy"]["status"] == "regressed"


def test_tolerance_band():
    o = {"m": {"x": 1.0}}
    n = {"m": {"x": 1.05}}
    assert rows(o, n)["m.x"]["status"] == "improved"  # tol=0 → exact delta counts
    d = rows(o, n, tol=0.1)["m.x"]
    assert d["status"] == "same" and d["delta"] == pytest.approx(0.05)
    assert rows(o, n, tol=0.04)["m.x"]["status"] == "improved"


def test_added_removed_never_regress():
    o = {"study": "s", "m": {"x": 1.0, "gone": 2.0}}
    n = {"study": "s", "m": {"x": 0.5, "fresh": 3.0}}  # x regressed (higher law)
    r = rows(o, n)
    assert r["m.gone"]["status"] == "removed"
    assert r["m.fresh"]["status"] == "added"
    assert r["m.gone"]["delta"] is None and r["m.fresh"]["delta"] is None


def test_bool_and_list_leaves_not_compared():
    o = {"flag": True, "arr": [1, 2], "m": {"x": 1.0}}
    n = {"flag": False, "arr": [9], "m": {"x": 1.0}}
    assert rows(o, n) == {"m.x": {"key": "m.x", "old": 1.0, "new": 1.0,
                                   "delta": 0.0, "status": "same",
                                   "direction": "higher"}}


# --- CLI contract ---------------------------------------------------------


def test_rc_contract(tmp_path):
    root = tmp_path / "site"
    a = mk(root, "old.json", OLD)
    b = mk(root, "new.json", NEW)  # accuracy up, drift down → no regression
    assert main([str(a), str(b)]) == 0
    c = mk(root, "bad.json", {"study": "s1",
                              "headline": {"grounding_accuracy": 0.7,
                                           "drift_rate": 0.1}})
    assert main([str(a), str(c)]) == 2  # accuracy regressed
    assert main([str(a), str(root / "nope.json")]) == 1
    broken = root / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert main([str(a), str(broken)]) == 1
    arr = root / "arr.json"
    arr.write_text("[1, 2]", encoding="utf-8")
    assert main([str(a), str(arr)]) == 1


def test_human_output_lines(tmp_path, capsys):
    root = tmp_path / "site"
    a = mk(root, "old.json", OLD)
    b = mk(root, "new.json", NEW)
    assert main([str(a), str(b)]) == 0
    out = capsys.readouterr().out
    assert "improved headline.grounding_accuracy: 0.8 -> 0.9" in out
    assert "(delta +0.1, higher-is-better)" in out
    assert "metrics=2 same=0 improved=2 regressed=0 added=0 removed=0" in out


def test_human_output_added_removed(tmp_path, capsys):
    root = tmp_path / "site"
    a = mk(root, "old.json", {"m": {"gone": 1.0}})
    b = mk(root, "new.json", {"m": {"fresh": 2.0}})
    assert main([str(a), str(b)]) == 0
    out = capsys.readouterr().out
    assert "removed m.gone (1.0)" in out
    assert "added m.fresh (2.0)" in out


def test_json_payload(capsys, tmp_path):
    root = tmp_path / "site"
    a = mk(root, "old.json", OLD)
    b = mk(root, "new.json", NEW)
    main([str(a), str(b), "--json", "--tolerance", "0.5"])
    d = json.loads(capsys.readouterr().out)
    assert d["old_file"] == str(a) and d["new_file"] == str(b)
    assert d["tolerance"] == 0.5
    assert d["old_study"] == "s1" and d["new_study"] == "s1"
    assert d["counts"] == {"same": 2, "improved": 0, "regressed": 0,
                           "added": 0, "removed": 0}
    assert {m["key"] for m in d["metrics"]} == {
        "headline.grounding_accuracy", "headline.drift_rate"}


def test_deterministic_sort(tmp_path):
    o = {"m": {"z": 1.0, "a": 1.0, "mid": 1.0}}
    n = {"m": {"z": 2.0, "a": 0.5, "mid": 1.5}}
    r1 = diff_metrics(o, n)
    r2 = diff_metrics(o, n)
    assert r1 == r2
    assert [m["key"] for m in r1] == ["m.a", "m.mid", "m.z"]


def test_readonly_mtime(tmp_path):
    root = tmp_path / "site"
    a = mk(root, "old.json", OLD)
    b = mk(root, "new.json", NEW)
    before = (a.stat().st_mtime_ns, b.stat().st_mtime_ns)
    main([str(a), str(b)])
    assert (a.stat().st_mtime_ns, b.stat().st_mtime_ns) == before


def test_diff_metrics_api_shape():
    m = diff_metrics({"m": {"x": 1}}, {"m": {"x": 2}})[0]
    assert m == {"key": "m.x", "old": 1.0, "new": 2.0, "delta": 1.0,
                 "status": "improved", "direction": "higher"}
