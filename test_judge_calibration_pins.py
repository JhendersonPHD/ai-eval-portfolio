"""Pins for tools/judge_calibration_svg.py — judge calibration SVG CLI (wave 184)."""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).parent
TOOL = REPO / "tools" / "judge_calibration_svg.py"


def _load():
    spec = importlib.util.spec_from_file_location("jcs", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


jcs = _load()


def _lines(rows):
    return [json.dumps(r) for r in rows]


def _rec(name="r1", score=0.8, label="pass", **kw):
    return {"name": name, "judge_score": score, "human_label": label, **kw}


def _rep(rows, title="Judge calibration", bins=jcs.DEFAULT_BINS):
    return jcs.build_report(_lines(rows), title, bins)


# ---------------------------------------------------------------- golden

def test_pin01_golden_clean_run():
    svg, viol, env, rc = _rep([_rec(name="a", score=0.9, label="pass"),
                               _rec(name="b", score=0.1, label="fail")])
    assert rc == 0 and viol == []
    assert env["schema"] == "l3-portfolio/judge-calibration/v1"
    assert svg.startswith("<svg ") and svg.rstrip().endswith("</svg>")
    assert env["summary"]["n_scored"] == 2
    assert env["summary"]["bins_specified"] == jcs.DEFAULT_BINS


def test_pin02_svg_a11y_and_zero_external():
    svg, _, _, _ = _rep([_rec(name="a", score=0.9, label="pass")])
    assert 'role="img"' in svg and 'aria-labelledby="jc-title jc-desc"' in svg
    # title/desc precede any drawing (text-alternative first-children law)
    i_title = svg.index('<title id="jc-title">')
    i_desc = svg.index('<desc id="jc-desc">')
    i_first_rect = svg.index("<rect")
    assert i_title < i_desc < i_first_rect
    # zero-external law
    assert "href=" not in svg and "src=" not in svg
    assert "http" not in svg.replace('xmlns="http://www.w3.org/2000/svg"', "")


# ---------------------------------------------------------------- label law

def test_pin03_label_law_bool_and_vocab():
    rows = [_rec(name="p1", score=0.5, label=True),
            _rec(name="p2", score=0.5, label="YES"),
            _rec(name="n1", score=0.5, label="False"),
            _rec(name="n2", score=0.5, label=" bad ")]
    _, viol, env, rc = _rep(rows)
    assert rc == 0 and viol == []
    ys = {r["name"]: r["y"] for r in env["records"]}
    assert ys == {"p1": 1, "p2": 1, "n1": 0, "n2": 0}


def test_pin04_unknown_label_violation_excluded():
    rows = [_rec(name="a", score=0.9, label="pass"),
            _rec(name="b", score=0.2, label="maybe")]
    _, viol, env, rc = _rep(rows)
    assert rc == 2
    assert viol == [{"kind": "unknown_label", "name": "b"}]
    assert env["summary"]["n_scored"] == 1


def test_pin05_missing_label_is_bad_record():
    _, viol, _, rc = _rep([{"name": "a", "judge_score": 0.5}])
    assert rc == 2
    assert viol == [{"kind": "bad_record", "name": "a"}]


# ---------------------------------------------------------------- bin law

def test_pin06_bin_index_law():
    b = jcs.bin_index
    assert b(0.0, 10) == 0
    assert b(0.099, 10) == 0
    assert b(0.1, 10) == 1
    assert b(0.999, 10) == 9
    assert b(1.0, 10) == 9  # last bin absorbs p == 1.0
    assert b(0.55, 4) == 2


def test_pin07_ece_mce_brier_law():
    # bin 9 (scores 0.9/1.0): acc 0.5, mean 0.95 -> gap -0.45
    # bin 0 (score 0.05): acc 1.0, mean 0.05 -> gap +0.95
    rows = [_rec(name="hi1", score=0.9, label="pass"),
            _rec(name="hi2", score=1.0, label="fail"),
            _rec(name="lo1", score=0.05, label="pass")]
    _, viol, env, rc = _rep(rows)
    assert rc == 0 and viol == []
    s = env["summary"]
    assert math.isclose(s["ece"], (2 / 3) * 0.45 + (1 / 3) * 0.95,
                        abs_tol=1e-12)
    assert math.isclose(s["mce"], 0.95, abs_tol=1e-12)
    assert s["worst_bin"] == 0  # |0.95| > |0.45|
    brier = ((0.9 - 1) ** 2 + (1.0 - 0) ** 2 + (0.05 - 1) ** 2) / 3
    assert math.isclose(s["brier"], brier, abs_tol=1e-12)


def test_pin08_worst_bin_tie_lowest_index():
    rows = [_rec(name="a", score=0.95, label="fail"),   # bin 9 gap -0.95
            _rec(name="b", score=0.05, label="pass")]   # bin 0 gap +0.95
    _, _, env, rc = _rep(rows)
    assert rc == 0
    assert env["summary"]["worst_bin"] == 0
    assert math.isclose(env["summary"]["mce"], 0.95, abs_tol=1e-12)


def test_pin09_empty_bins_excluded_from_metrics():
    # only bin 9 non-empty (score 1.0 all pass: gap 0); bins 0..8 carry n == 0
    rows = [_rec(name=f"r{i}", score=1.0, label="pass") for i in range(3)]
    _, _, env, rc = _rep(rows)
    assert rc == 0
    assert env["summary"]["ece"] == 0.0
    assert env["summary"]["mce"] == 0.0
    assert env["summary"]["worst_bin"] == 9  # only non-empty bin wins tie
    detail = {r["bin"]: r for r in env["bins_detail"]}
    assert detail[0]["n"] == 0 and detail[0]["accuracy"] is None
    assert detail[9]["n"] == 3


def test_pin10_perfect_calibration_ece_zero():
    # every non-empty bin has accuracy == mean score -> zero gaps
    rows = ([_rec(name=f"f{i}", score=0.0, label="fail") for i in range(4)]
            + [_rec(name=f"p{i}", score=1.0, label="pass") for i in range(6)])
    _, _, env, rc = _rep(rows)
    assert rc == 0
    assert env["summary"]["ece"] == 0.0
    assert env["summary"]["mce"] == 0.0


# ------------------------------------------------------------- violations

def test_pin11_violations_kinds_and_sort():
    lines = ['{"name": "z", "judge_score": 2.0, "human_label": "pass"}',
             '{"name": "a", "judge_score": "hi", "human_label": "pass"}',
             'not json',
             '{"judge_score": 0.5, "human_label": "pass"}',
             '{"name": "m", "judge_score": 0.5, "human_label": "unsure"}']
    _, viol, _, rc = jcs.build_report(lines, "t")
    assert rc == 2
    kinds = [(v["kind"], v["name"]) for v in viol]
    assert kinds == sorted(kinds)
    assert {"bad_json", "score_out_of_range", "bad_record",
            "unknown_label"} <= {k for k, _ in kinds}


def test_pin12_empty_input():
    _, viol, _, rc = _rep([])
    assert rc == 2
    assert viol == [{"kind": "empty_input", "name": ""}]


def test_pin13_determinism():
    rows = [_rec(name=f"r{i}", score=i / 20, label="pass" if i % 2 else "fail")
            for i in range(1, 21)]
    a = _rep(rows)
    b = _rep(rows)
    assert a[0] == b[0] and a[2] == b[2] and a[3] == b[3]


# ---------------------------------------------------------------- CLI

def test_pin14_cli_rc_and_artifacts(tmp_path):
    src = tmp_path / "in.jsonl"
    src.write_text("\n".join(_lines([
        _rec(name="a", score=0.9, label="pass"),
        _rec(name="b", score=0.2, label="fail")])) + "\n", encoding="utf-8")
    out = tmp_path / "cal.svg"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(src), "--out", str(out), "--json"],
        capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    env = json.loads(proc.stdout)
    assert env["schema"] == "l3-portfolio/judge-calibration/v1"
    assert out.exists() and out.read_text().startswith("<svg ")
    summary = out.with_suffix(".json")
    assert summary.exists()
    assert json.loads(summary.read_text())["summary"]["n_scored"] == 2


def test_pin15_cli_violation_rc_and_bad_bins(tmp_path):
    src = tmp_path / "in.jsonl"
    src.write_text('{"name": "a", "judge_score": 5, "human_label": "pass"}\n',
                   encoding="utf-8")
    out = tmp_path / "cal.svg"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(src), "--out", str(out)],
        capture_output=True, text=True)
    assert proc.returncode == 2
    assert "violations: 1" in proc.stderr
    proc2 = subprocess.run(
        [sys.executable, str(TOOL), str(src), "--out", str(out), "--bins", "0"],
        capture_output=True, text=True)
    assert proc2.returncode == 1


def test_pin16_example_dogfood_clean():
    example = REPO / "tools" / "judge_calibration_example.jsonl"
    assert example.exists()
    lines = example.read_text(encoding="utf-8").splitlines()
    svg, viol, env, rc = jcs.build_report(lines, "Judge calibration")
    assert rc == 0 and viol == []
    assert env["summary"]["n_scored"] == len(lines) == 15
    assert 0.0 <= env["summary"]["ece"] <= 1.0
    assert svg.count("<circle") == sum(
        1 for r in env["bins_detail"] if r["n"])  # one marker per non-empty bin