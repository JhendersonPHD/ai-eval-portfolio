"""Pins for tools/rubric_scorecard_md.py — rubric scorecard MD exporter (wave 185)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).parent
TOOL = REPO / "tools" / "rubric_scorecard_md.py"


def _load():
    spec = importlib.util.spec_from_file_location("rsm", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rsm = _load()


def _obj(rows, **kw):
    return {"rows": rows, **kw}


def _row(name="a", criterion="acc", score=0.8, **kw):
    return {"name": name, "criterion": criterion, "score": score, **kw}


def _build(obj, title="T", thr=rsm.DEFAULT_THRESHOLD):
    return rsm.build_scorecard(obj, title, thr)


# ---------------------------------------------------------------- golden

def test_pin01_golden_structure_and_ranking():
    md, viol, env, rc = _build(_obj([
        _row("lo", "acc", 0.4), _row("lo", "tone", 0.5),
        _row("hi", "acc", 0.9), _row("hi", "tone", 0.8),
    ]))
    assert rc == 0 and viol == []
    assert md.startswith("# T Rubric Scorecard\n")
    assert "| Rank | Item | Total | Verdict | acc | tone |" in md
    # hi total = (0.9+0.8)/2 = 0.85 -> rank 1 PASS; lo = 0.45 -> FAIL
    assert env["ranked"][0]["name"] == "hi" and env["ranked"][0]["rank"] == 1
    assert env["ranked"][0]["verdict"] == "PASS"
    assert env["ranked"][1]["name"] == "lo" and env["ranked"][1]["verdict"] == "FAIL"
    assert "**FAIL**" in md and "| 1 | hi | 0.850 | PASS |" in md
    assert rsm.GENERATOR_LINE in md


def test_pin02_weighted_total_law():
    # accuracy w=2, tone w=1, format default 1: (2*0.9 + 0.8 + 0.75)/4
    md, viol, env, rc = _build(_obj([
        _row("a", "accuracy", 0.9), _row("a", "tone", 0.8),
        _row("a", "format", 0.75),
    ], weights={"accuracy": 2.0, "tone": 1.0}))
    assert rc == 0 and viol == []
    assert abs(env["ranked"][0]["total"] - 3.35 / 4) < 1e-12
    assert "accuracy=2.000" in md and "tone=1.000" in md


def test_pin03_tie_break_name_ascending():
    md, _, env, rc = _build(_obj([
        _row("zed", "acc", 0.5), _row("abe", "acc", 0.5),
    ]))
    assert rc == 0
    assert [r["name"] for r in env["ranked"]] == ["abe", "zed"]
    assert [r["rank"] for r in env["ranked"]] == [1, 2]


def test_pin04_missing_criterion_na_not_zero_filled():
    # a has acc only; b has acc+tone. a total = its own score, never diluted
    _, viol, env, rc = _build(_obj([
        _row("a", "acc", 1.0),
        _row("b", "acc", 0.2), _row("b", "tone", 0.2),
    ]))
    assert rc == 0 and viol == []
    by = {r["name"]: r for r in env["ranked"]}
    assert abs(by["a"]["total"] - 1.0) < 1e-12
    assert abs(by["b"]["total"] - 0.2) < 1e-12
    md = rsm.render_md(env)
    # a lacks tone -> n/a cell, and a's row shows n/a
    a_line = [ln for ln in md.splitlines() if ln.startswith("| 1 | a ")][0]
    assert "n/a" in a_line


# ---------------------------------------------------------------- highlight

def test_pin05_threshold_boundary_pass_law():
    # total == threshold -> PASS (>= boundary law)
    _, _, env, rc = _build(_obj([_row("a", "acc", 0.7)]), thr=0.7)
    assert rc == 0
    assert env["ranked"][0]["verdict"] == "PASS"
    _, _, env2, _ = _build(_obj([_row("a", "acc", 0.699)]), thr=0.7)
    assert env2["ranked"][0]["verdict"] == "FAIL"


def test_pin06_cell_marker_and_bold_fail():
    md, _, _, _ = _build(_obj([
        _row("a", "acc", 0.9), _row("a", "tone", 0.4),
    ]), thr=0.7)
    assert "0.400 !" in md  # below-threshold cell marker
    assert "0.900 |" in md or "0.900 " in md  # passing cell unmarked
    assert "**FAIL**" in md  # total 0.65 < 0.7
    assert "`!` marks a criterion score below" in md


# ---------------------------------------------------------------- weights

def test_pin07_bad_weights_fallback_one():
    _, viol, env, rc = _build(_obj([_row("a", "acc", 0.5)],
                                   weights={"acc": -1.0}))
    assert rc == 2
    assert {"kind": "bad_weights", "name": "acc"} in viol
    # fallback 1.0 -> total == score
    assert abs(env["ranked"][0]["total"] - 0.5) < 1e-12


def test_pin08_zero_weights_excluded_from_ranking():
    _, viol, env, rc = _build(_obj([
        _row("a", "acc", 0.9), _row("a", "tone", 0.9),
    ], weights={"acc": 0.0, "tone": 0.0}))
    assert rc == 2
    assert {"kind": "zero_weights", "name": "a"} in viol
    assert env["ranked"] == [{"rank": None, "name": "a", "total": None,
                              "scores": {"acc": 0.9, "tone": 0.9},
                              "verdict": None}]
    md = rsm.render_md(env)
    assert "| — | a | n/a | n/a | 0.900 | 0.900 |" in md


# ---------------------------------------------------------------- violations

def test_pin09_row_violations_and_sort():
    rows = [_row("z", "acc", 2.0),           # score_out_of_range
            {"name": "", "criterion": "acc", "score": 0.5},   # bad_row idx 1
            _row("m", "acc", True),          # bool rejected -> score_out_of_range
            "not-a-dict",                    # bad_row idx 3
            _row("ok", "acc", 0.5)]
    _, viol, env, rc = _build(_obj(rows))
    assert rc == 2
    pairs = [(v["kind"], v["name"]) for v in viol]
    assert pairs == sorted(pairs)
    assert ("score_out_of_range", "z") in pairs
    assert ("score_out_of_range", "m") in pairs
    assert ("bad_row", "1") in pairs and ("bad_row", "3") in pairs
    assert env["summary"]["n_items"] == 1


def test_pin10_empty_input():
    _, viol, _, rc = _build(_obj([]))
    assert rc == 2
    assert viol == [{"kind": "empty_input", "name": ""}]


def test_pin11_pipe_and_newline_escape():
    md, _, _, _ = _build(_obj([_row("a|b\nc", "acc", 0.8)]))
    assert "a\\|b c" in md
    assert "| a|b" not in md


def test_pin12_criteria_columns_alphabetical():
    _, _, env, _ = _build(_obj([
        _row("a", "zebra", 0.5), _row("a", "alpha", 0.5),
        _row("a", "mike", 0.5),
    ]))
    assert env["summary"]["criteria"] == ["alpha", "mike", "zebra"]
    md = rsm.render_md(env)
    header = [ln for ln in md.splitlines() if ln.startswith("| Rank |")][0]
    assert header.index("alpha") < header.index("mike") < header.index("zebra")


def test_pin13_determinism():
    obj = _obj([_row(f"i{j%3}", f"c{j%2}", (j % 10) / 10) for j in range(9)],
               weights={"c0": 1.5})
    a = _build(obj)
    b = _build(obj)
    assert a == b


# ---------------------------------------------------------------- CLI

def test_pin14_cli_rc_json_and_date(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(_obj([_row("a", "acc", 0.9)])),
                   encoding="utf-8")
    out = tmp_path / "card.md"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(src), "--out", str(out),
         "--title", "X", "--date", "2026-12-21", "--json"],
        capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    env = json.loads(proc.stdout)
    assert env["schema"] == "l3-portfolio/rubric-scorecard/v1"
    md = out.read_text()
    assert "- Generated: 2026-12-21" in md and rsm.GENERATOR_LINE in md
    assert md.startswith("# X Rubric Scorecard\n")
    # no wall clock by default
    proc2 = subprocess.run(
        [sys.executable, str(TOOL), str(src), "--out", str(out)],
        capture_output=True, text=True)
    assert proc2.returncode == 0
    assert "- Generated:" not in out.read_text().replace(
        rsm.GENERATOR_LINE, "")


def test_pin15_cli_violation_and_failure_rc(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(_obj([_row("a", "acc", 9.0)])),
                   encoding="utf-8")
    out = tmp_path / "card.md"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(src), "--out", str(out)],
        capture_output=True, text=True)
    assert proc.returncode == 2
    assert "violations: 1" in proc.stderr
    # bad threshold -> rc 1
    proc2 = subprocess.run(
        [sys.executable, str(TOOL), str(src), "--out", str(out),
         "--threshold", "1.5"],
        capture_output=True, text=True)
    assert proc2.returncode == 1
    # bad shape (list instead of object) -> rc 1
    src3 = tmp_path / "bad.json"
    src3.write_text("[]", encoding="utf-8")
    proc3 = subprocess.run(
        [sys.executable, str(TOOL), str(src3), "--out", str(out)],
        capture_output=True, text=True)
    assert proc3.returncode == 1


def test_pin16_example_dogfood():
    example = REPO / "tools" / "rubric_scorecard_example.json"
    obj = json.loads(example.read_text(encoding="utf-8"))
    md, viol, env, rc = rsm.build_scorecard(obj, obj["title"], 0.7)
    assert rc == 0 and viol == []
    # agent-a: (2*0.9 + 0.8 + 0.75)/4 = 0.8375 PASS rank 1
    # agent-b: (2*0.6 + 0.9 + 0.95)/4 = 0.7625 PASS rank 2
    # agent-c: (2*0.4 + 0.5)/3    = 0.4333 FAIL rank 3
    order = [(r["name"], r["rank"], r["verdict"]) for r in env["ranked"]]
    assert order == [("agent-a", 1, "PASS"), ("agent-b", 2, "PASS"),
                     ("agent-c", 3, "FAIL")]
    assert abs(env["ranked"][0]["total"] - 0.8375) < 1e-12
    assert "**FAIL**" in md
    assert "agent-c" in md and "n/a" in md  # agent-c lacks format -> n/a