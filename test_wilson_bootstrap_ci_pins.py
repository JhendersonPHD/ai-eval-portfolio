#!/usr/bin/env python3
"""Wave 178 pins — tools/wilson_bootstrap_ci.py (queue head w2415-3).

15 pins over the seeded Wilson/bootstrap CI calculator: closed-form Wilson
golden values + exact edge behavior, z derivation by bisection on erf,
bootstrap reproducibility law (same seed => identical bounds), schema
acceptance (bool + verdict-string keys), bad_line/empty_log violations,
house rc law (0/2/1), JSON schema id + deterministic path sort, and a
live guarded smoke over the repo's real runs/eval-pipeline-production/
golden_set.jsonl corpus.
"""
from __future__ import annotations

import importlib.util
import json
import pytest
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "wilson_bootstrap_ci.py"

_spec = importlib.util.spec_from_file_location("wilson_bootstrap_ci", TOOL)
wb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wb)

GOLDEN_SET = REPO / "runs" / "eval-pipeline-production" / "golden_set.jsonl"


def _write_log(tmp_path: Path, lines: list[str], name: str = "log.jsonl") -> Path:
    p = tmp_path / name
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_pin01_wilson_golden_values_7_of_10():
    z = wb.z_for_confidence(0.95)
    assert abs(z - 1.959964) < 1e-4
    low, high = wb.wilson_ci(7, 10, z)
    assert abs(low - 0.39677) < 1e-3
    assert abs(high - 0.89221) < 1e-3


def test_pin02_wilson_contains_rate_and_clamps():
    z = wb.z_for_confidence(0.95)
    low, high = wb.wilson_ci(60, 100, z)
    assert low <= 0.6 <= high
    assert 0.0 <= low < high <= 1.0


def test_pin03_wilson_edges_exact():
    z = wb.z_for_confidence(0.95)
    _, high = wb.wilson_ci(10, 10, z)
    assert high == 1.0
    low, _ = wb.wilson_ci(0, 10, z)
    assert low == 0.0


def test_pin04_wilson_narrower_with_larger_n():
    z = wb.z_for_confidence(0.95)
    lo25, hi25 = wb.wilson_ci(13, 25, z)  # p = 0.52
    lo100, hi100 = wb.wilson_ci(52, 100, z)  # p = 0.52
    assert (hi100 - lo100) < (hi25 - lo25)


def test_pin05_bootstrap_same_seed_identical():
    outcomes = [True] * 60 + [False] * 40
    a = wb.bootstrap_ci(outcomes, 20261221, 500, 0.05)
    b = wb.bootstrap_ci(outcomes, 20261221, 500, 0.05)
    assert a == b


def test_pin06_bootstrap_seed_changes_bounds():
    outcomes = [True] * 60 + [False] * 40
    a = wb.bootstrap_ci(outcomes, 1, 500, 0.05)
    b = wb.bootstrap_ci(outcomes, 2, 500, 0.05)
    assert a != b


def test_pin07_bootstrap_contains_pass_rate():
    outcomes = [True] * 60 + [False] * 40
    low, high = wb.bootstrap_ci(outcomes, 20261221, 2000, 0.05)
    assert low <= 0.6 <= high


def test_pin08_bootstrap_all_pass_is_one():
    outcomes = [True] * 50
    low, high = wb.bootstrap_ci(outcomes, 7, 300, 0.05)
    assert (low, high) == (1.0, 1.0)


def test_pin09_parse_outcome_schema():
    assert wb.parse_outcome('{"pass": true}') == (True, None)
    assert wb.parse_outcome('{"passed": false}') == (False, None)
    assert wb.parse_outcome('{"ok": true}') == (True, None)
    assert wb.parse_outcome('{"status": "PASS"}') == (True, None)
    assert wb.parse_outcome('{"result": "fail"}') == (False, None)
    assert wb.parse_outcome('{"ok": 1}') == (None, "bad_line")
    assert wb.parse_outcome("not json") == (None, "bad_line")
    assert wb.parse_outcome("[1, 2]") == (None, "bad_line")
    assert wb.parse_outcome('{"x": 1}') == (None, "bad_line")


def test_pin10_bad_line_and_empty_log_violations(tmp_path, capsys):
    good = _write_log(tmp_path, ['{"pass": true}', '{"status": "fail"}'])
    bad = _write_log(tmp_path, ['{"pass": true}', "oops", '{"x": 1}'], "bad.jsonl")
    empty = _write_log(tmp_path, [], "empty.jsonl")
    assert wb.main([str(bad), str(empty), str(good), "--json"]) == 2
    rep = json.loads(capsys.readouterr().out)
    kinds = [v.split(":")[-1] for v in rep["violations"]]
    assert kinds.count("bad_line") == 2
    assert "empty_log" in kinds
    est = {e["path"]: e for e in rep["estimates"]}
    assert est[str(bad)]["n"] == 1
    assert est[str(good)]["n"] == 2
    assert est[str(empty)]["n"] == 0


def test_pin11_rc_law_zero_and_one(tmp_path, capsys):
    good = _write_log(tmp_path, ['{"pass": true}'])
    assert wb.main([str(good), "--bootstrap-iters", "50"]) == 0
    capsys.readouterr()
    assert wb.main([str(tmp_path / "missing.jsonl")]) == 1


def test_pin12_json_schema_and_deterministic_sort(tmp_path, capsys):
    a = _write_log(tmp_path, ['{"pass": true}'], "aaa.jsonl")
    b = _write_log(tmp_path, ['{"pass": false}'], "zzz.jsonl")
    assert wb.main([str(b), str(a), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["schema"] == "l3-portfolio/ci-estimate/v1"
    assert set(rep) == {"schema", "seed", "bootstrap_iters", "confidence",
                        "estimates", "violations"}
    paths = [e["path"] for e in rep["estimates"]]
    assert paths == sorted(str(p.resolve()) for p in (a, b))
    est = rep["estimates"][1]
    assert est["bootstrap"]["seed"] == wb.DEFAULT_SEED
    assert est["bootstrap"]["iters"] == wb.DEFAULT_ITERS


def test_pin13_z_monotonic_in_confidence():
    z90 = wb.z_for_confidence(0.90)
    z95 = wb.z_for_confidence(0.95)
    z99 = wb.z_for_confidence(0.99)
    assert z90 < z95 < z99
    with pytest.raises(ValueError):
        wb.z_for_confidence(1.0)


def test_pin14_cli_text_output(tmp_path, capsys):
    log = _write_log(tmp_path, ['{"pass": true}'] * 8 + ['{"pass": false}'] * 2)
    rc = wb.main([str(log), "--seed", "5", "--bootstrap-iters", "100"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "n=10 passes=8 rate=0.8000" in out
    assert "wilson" in out and "bootstrap" in out and "seed=5" in out


def test_pin15_live_smoke_golden_set_corpus(tmp_path, capsys):
    if not GOLDEN_SET.is_file():
        pytest.skip("golden_set.jsonl corpus absent")
    lines = []
    for raw in GOLDEN_SET.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        obj = json.loads(raw)
        lines.append(json.dumps({"pass": obj["expected_verdict"] == "accept"}))
    log = _write_log(tmp_path, lines, "derived.jsonl")
    rc = wb.main([str(log), "--json"])
    rep = json.loads(capsys.readouterr().out)
    assert rc == 0
    est = rep["estimates"][0]
    n_lines = len(lines)
    assert est["n"] == n_lines
    assert est["violations"] == []
    rate = est["pass_rate"]
    assert est["wilson"]["low"] <= rate <= est["wilson"]["high"]
    assert est["bootstrap"]["low"] <= rate <= est["bootstrap"]["high"]
