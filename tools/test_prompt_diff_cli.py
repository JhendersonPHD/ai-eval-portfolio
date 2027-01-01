"""Unit tests for tools/prompt_diff_cli.py (paired prompt-slice regression)."""

import json
import math
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

import pytest

from prompt_diff_cli import (InputError, Z_FOR_ALPHA, analyze, load_rows,
                             main, mcnemar_exact_p, paired_bootstrap_ci,
                             percentile, self_audit, slice_stats, verdict_for,
                             wilson)

HERE = Path(__file__).parent
FIXTURE = HERE / "prompt_diff_cli_example.jsonl"
Z = Z_FOR_ALPHA["0.05"]

BIN = [("t1", Fraction(1), Fraction(1)),
       ("t2", Fraction(1), Fraction(0)),
       ("t3", Fraction(1), Fraction(0)),
       ("t4", Fraction(0), Fraction(1)),
       ("t5", Fraction(0), Fraction(0))]


def rows_from(text):
    return load_rows(text, "task", "slice", "base", "new")

# ---------------------------------------------------------------- ingest

def test_load_rows_keys_slices_and_defaults():
    rows = rows_from('{"base": 1, "new": 0.5}\n'
                     '{"task": "a", "slice": ["x", "x", "y"],'
                     ' "base": 0, "new": 1}')
    assert rows[0][0] == "t1" and rows[0][1] == ["all"]
    assert rows[1] == ("a", ["x", "y"], Fraction(0), Fraction(1))
    rows = load_rows('{"score_a": 0.25, "score_b": 1}', "task", "grp",
                     "score_a", "score_b")
    assert rows[0][2] == Fraction(1, 4) and rows[0][3] == 1


@pytest.mark.parametrize("line,frag", [
    ('{"base": 1}', "missing key"),
    ('not json', "invalid JSON"),
    ('{"base": 1, "new": 0, "slice": []}', "non-empty list"),
    ('{"base": 1, "new": 0, "slice": [3]}', "must be non-empty strings"),
    ('{"base": 1.5, "new": 0}', "outside [0,1]"),
    ('{"base": "abc", "new": 0}', "is not a number"),
])
def test_load_rows_rejects(line, frag):
    with pytest.raises(InputError) as e:
        rows_from(line)
    assert frag in str(e.value)


# ---------------------------------------------------------------- stats

def test_wilson_endpoints_and_empty():
    lo, hi = wilson(0, 10, Z)
    assert lo <= 1e-12 and 0 < hi < 0.4
    lo, hi = wilson(10, 10, Z)
    assert lo > 0.6 and hi >= 1 - 1e-12
    assert wilson(0, 0, Z) == (None, None)
    lo, hi = wilson(4, 10, Z)
    assert lo < 0.4 < hi


def test_percentile_linear():
    assert percentile([1, 2, 3, 4], 0.5) == 2.5
    assert percentile([1, 2, 3, 4], 0.0) == 1
    assert percentile([1, 2, 3, 4], 1.0) == 4
    assert percentile([7], 0.37) == 7
    assert percentile([], 0.5) is None


def test_mcnemar_exact_values():
    assert mcnemar_exact_p(0, 0) == Fraction(1)
    assert mcnemar_exact_p(10, 0) == Fraction(1, 512)
    assert mcnemar_exact_p(8, 2) == Fraction(7, 64)
    assert mcnemar_exact_p(1, 1) == Fraction(1)      # clamped from 1.5
    assert mcnemar_exact_p(0, 10) == Fraction(1, 512)  # symmetric


def test_paired_bootstrap_ci_deterministic_and_degenerate():
    diffs = [1.0, -1.0, 0.0, 0.5]
    a = paired_bootstrap_ci(diffs, 200, 11, 0.05)
    b = paired_bootstrap_ci(diffs, 200, 11, 0.05)
    assert a == b and a[0] <= a[1]
    assert paired_bootstrap_ci(diffs, 0, 11, 0.05) == (None, None)
    assert paired_bootstrap_ci([0.0] * 5, 50, 3, 0.05) == (0.0, 0.0)


@pytest.mark.parametrize("ci,want", [((None, None), "undecided"),
                                     ((-0.2, -0.01), "regression"),
                                     ((0.01, 0.2), "improvement"),
                                     ((-0.1, 0.1), "flat"),
                                     ((0.0, 0.0), "flat")])
def test_verdict_for(ci, want):
    assert verdict_for(*ci) == want


def test_slice_stats_exact_fractions():
    st = slice_stats(BIN, Z, 0, 0, 0.05)
    assert st["n"] == 5 and st["binary"] is True
    assert st["base_rate"] == Fraction(3, 5)
    assert st["new_rate"] == Fraction(2, 5)
    assert st["delta"] == Fraction(-1, 5)
    assert (st["flip_up"], st["flip_down"]) == (1, 2)
    assert st["mcnemar_p"] == mcnemar_exact_p(1, 2)
    assert st["verdict"] == "undecided"              # reps=0 -> no CI
    partial = [("t", Fraction(1, 2), Fraction(3, 4))]
    st2 = slice_stats(partial, Z, 0, 0, 0.05)
    assert st2["binary"] is False
    assert st2["mcnemar_p"] is None
    assert st2["base_wilson"] == (None, None)


# ---------------------------------------------------------------- analyze

def analyze_fixture(**kw):
    rows = rows_from(FIXTURE.read_text())
    kw.setdefault("reps", 200)
    return analyze(rows, Z, kw.pop("reps"), 7, 0.05,
                   kw.pop("min_n", 1), kw.pop("gate_delta", None),
                   kw.pop("gate_p", None), kw.pop("include_slices", None))


def test_analyze_slice_math_exact():
    rep = analyze_fixture(reps=0)
    by = {s["slice"]: s for s in rep["slices"]}
    assert [s["slice"] for s in rep["slices"]] == ["all", "math", "code"]
    m = by["math"]
    assert m["n"] == 10 and m["base_rate"] == Fraction(11, 20)
    assert m["new_rate"] == Fraction(27, 40)
    assert m["delta"] == Fraction(1, 8)
    c = by["code"]
    assert c["n"] == 6 and c["delta"] == Fraction(-11, 24)
    a = by["all"]
    assert a["n"] == 14 and a["base_rate"] == Fraction(17, 28)
    assert a["new_rate"] == Fraction(31, 56)
    assert a["delta"] == Fraction(-3, 56)
    # multi-slice row lands in every named slice: x01 down in both math+code
    assert (by["math"]["flip_down"], by["code"]["flip_down"]) == (2, 3)


def test_analyze_worst_order_and_filter():
    rep = analyze_fixture(reps=0)
    assert [w["task"] for w in rep["worst"]] == ["c01", "c02", "m03", "x01"]
    assert rep["worst"][3]["slice"] == "math"
    rep2 = analyze_fixture(reps=0, include_slices={"code"})
    assert [s["slice"] for s in rep2["slices"]] == ["all", "code"]
    assert [w["task"] for w in rep2["worst"]] == ["c01", "c02", "x01"]
    # x02 partial credit improvement must never appear in worst
    assert all(w["task"] != "x02" for w in rep["worst"])


def test_analyze_gates():
    rep = analyze_fixture(reps=0, gate_delta=Fraction(1, 50))
    assert rep["gate"] == "fail"
    fails = {s["slice"]: s["gate_fail_reasons"] for s in rep["slices"]
             if s["gate_fail_reasons"]}
    assert set(fails) == {"all", "code"}
    assert "breaches" in fails["all"][0]
    rep2 = analyze_fixture(reps=0, gate_delta=Fraction(1, 2))
    assert rep2["gate"] == "pass"
    # min-n excludes tiny slices from gating entirely
    rep3 = analyze_fixture(reps=0, gate_delta=Fraction(1, 50), min_n=20)
    assert rep3["gate"] == "pass"
    assert all(s["gate_ignored"] for s in rep3["slices"])
    # gate-p: significant binary regression
    rows = [(f"t{i}", ["s"], Fraction(1), Fraction(0)) for i in range(8)]
    rows += [(f"u{i}", ["s"], Fraction(1), Fraction(1)) for i in range(2)]
    rep4 = analyze(rows, Z, 0, 7, 0.05, 1, None, Fraction(1, 20), None)
    assert rep4["gate"] == "fail"
    assert rep4["slices"][1]["gate_fail_reasons"][0].startswith("McNemar")
    # no gates requested -> gate is 'none'
    assert analyze_fixture(reps=0)["gate"] == "none"


# ---------------------------------------------------------------- audit

def test_self_audit_clean_and_tamper():
    rows = rows_from(FIXTURE.read_text())
    rep = analyze(rows, Z, 100, 7, 0.05, 1, None, None, None)
    assert self_audit(rows, rep, Z, 100, 7, 0.05) == []
    rep["slices"][0]["base_rate"] += Fraction(1, 100)
    d = self_audit(rows, rep, Z, 100, 7, 0.05)
    assert any("base_rate" in x for x in d)
    rep2 = analyze(rows, Z, 100, 7, 0.05, 1, None, None, None)
    rep2["slices"][2]["flip_down"] += 1
    d2 = self_audit(rows, rep2, Z, 100, 7, 0.05)
    assert any("flip_down" in x for x in d2)
    rep3 = analyze(rows, Z, 100, 7, 0.05, 1, None, None, None)
    rep3["slices"][1]["n"] -= 1                      # recount mismatch path
    d3 = self_audit(rows, rep3, Z, 100, 7, 0.05)
    assert any("!= recount" in x for x in d3)
    rep4 = analyze(rows, Z, 100, 7, 0.05, 1, None, None, None)
    lo, hi = rep4["slices"][2]["delta_ci"]
    rep4["slices"][2]["delta_ci"] = (hi, lo)         # inverted CI
    d4 = self_audit(rows, rep4, Z, 100, 7, 0.05)
    assert any("inverted" in x or "verdict" in x for x in d4)


# ---------------------------------------------------------------- CLI

def test_cli_text_rc0_and_determinism(tmp_path, capsys):
    assert main([str(FIXTURE), "--reps", "200"]) == 0
    a = capsys.readouterr().out
    assert "l3-portfolio/prompt-diff/v1" in a and "gate: none" in a
    assert main([str(FIXTURE), "--reps", "200"]) == 0
    assert capsys.readouterr().out == a              # byte-identical rerun


def test_cli_gate_fail_rc1(tmp_path, capsys):
    assert main([str(FIXTURE), "--reps", "0", "--gate-delta", "0.02"]) == 1
    out = capsys.readouterr().out
    assert "FAIL all" in out and "FAIL code" in out
    assert main([str(FIXTURE), "--reps", "0", "--gate-delta", "0.9"]) == 0


def test_cli_reps0_undecided(tmp_path, capsys):
    assert main([str(FIXTURE), "--reps", "0"]) == 0
    assert "undecided" in capsys.readouterr().out


def test_cli_formats_and_artifacts(tmp_path, capsys):
    out, sweep, svg = tmp_path / "o.md", tmp_path / "s.csv", tmp_path / "r.svg"
    assert main([str(FIXTURE), "--format", "md", "--reps", "50",
                 "--sweep", str(sweep), "--svg", str(svg),
                 "--out", str(out)]) == 0
    assert "l3-portfolio/prompt-diff/v1" in out.read_text()
    rows = sweep.read_text().strip().splitlines()
    assert rows[0].startswith("slice,n,gate_ignored,") and len(rows) == 4
    ET.fromstring(svg.read_text())
    j = tmp_path / "o.json"
    assert main([str(FIXTURE), "--format", "json", "--reps", "0",
                 "--out", str(j)]) == 0
    doc = json.loads(j.read_text())
    assert doc["audit"] == [] and doc["gate"] == "none"
    assert math.isclose(doc["slices"][1]["delta"], 0.125)


def test_cli_slice_filter_and_bad_args(tmp_path, capsys):
    assert main([str(FIXTURE), "--reps", "0", "--slice", "math"]) == 0
    out = capsys.readouterr().out
    assert "code" not in out                       # filtered: no code rows
    assert main([str(FIXTURE), "--slice", "nope"]) == 2
    assert "unknown slice" in capsys.readouterr().err
    with pytest.raises(SystemExit):                   # alpha not in table
        main([str(FIXTURE), "--alpha", "0.5"])
    assert main([str(FIXTURE), "--reps", "-1"]) == 2
    assert main([str(FIXTURE), "--gate-p", "0"]) == 2
    assert main([str(tmp_path / "missing.jsonl")]) == 2


def test_cli_single_flip_is_flat_not_regression(capsys):
    rows = [json.dumps({"task": f"t{i}", "slice": "s",
                        "base": 1 if i == 0 else 0, "new": 1 if i == 0 else 0})
            for i in range(10)]
    src = Path("/tmp") / "pd_single.jsonl"
    src.write_text("\n".join(rows))
    assert main([str(src), "--reps", "2000", "--seed", "5"]) == 0
    body = capsys.readouterr().out
    assert all("regression" not in ln for ln in body.splitlines()[1:])
    src.unlink()


def test_protected_archive_refused(tmp_path):
    src = tmp_path / "in.jsonl"
    src.write_text('{"base": 1, "new": 0}')
    assert main(["/home/jonathon/ZWork/x.jsonl"]) == 2
    assert main([str(src), "--out", "/home/jonathon/Probate/o.txt"]) == 2
    assert main([str(src), "--svg", "koopa:/mnt/backup/r.svg"]) == 2
