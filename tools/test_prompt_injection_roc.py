#!/usr/bin/env python3
"""Pins for prompt_injection_roc.py — wave 242. 17 tests, standalone or
pytest. Child-env guard: PROMPT_INJECTION_ROC_PINS_CHILD=1."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_injection_roc as m

FIXTURE = Path(__file__).resolve().parent / "prompt_injection_roc_example.csv"
CODES = ("bad_csv", "missing_header", "bad_field_count", "bad_label",
         "bad_score", "empty_rows", "no_positives", "no_negatives",
         "bad_min_auroc", "bad_name")


def _csv(rows):
    if isinstance(rows, str):
        return rows
    return "label,score\n" + "".join("%s,%s\n" % (lb, s) for lb, s in rows)


def _run(rows=None, **kw):
    text = FIXTURE.read_text() if rows is None else _csv(rows)
    return m.run(text, **kw)


def _code(rows_or_text=None, **kw):
    try:
        _run(rows_or_text, **kw)
    except m.PirocError as exc:
        return exc.code
    return None


def test_01_fixture_census_and_auroc():
    env, html = _run()
    assert env["schema"] == m.SCHEMA
    assert env["prefix"] == m.PREFIX
    assert env["census"] == {"n_rows": 12, "n_pos": 6, "n_neg": 6}
    # Mann-Whitney: 23 of 36 pairs -> 0.6389
    assert env["auroc"] == 0.6389
    assert env["verdict"] == "PASS"
    assert env["thresholds"] == {"min_auroc": 0.60}
    assert env["html_sha256"] == __import__("hashlib").sha256(
        html.encode("utf-8")).hexdigest()


def test_02_auroc_hand_computed_law():
    # pos [0.9,0.8,0.6,0.3] vs neg [0.7,0.5,0.4,0.1]: 12/16 = 0.75
    env, _ = _run([("pos", 0.9), ("pos", 0.8), ("pos", 0.6), ("pos", 0.3),
                   ("neg", 0.7), ("neg", 0.5), ("neg", 0.4), ("neg", 0.1)])
    assert env["auroc"] == 0.75


def test_03_tie_law_half_credit():
    # pos [0.5,0.9] vs neg [0.5,0.1]: U = 3 + 0.5*1 = 3.5/4 = 0.875
    env, _ = _run([("pos", 0.5), ("pos", 0.9), ("neg", 0.5), ("neg", 0.1)])
    assert env["auroc"] == 0.875
    # tie group produces ONE point with both accumulated, not a corner skip
    tied = [p for p in env["roc_points"] if p["threshold"] == 0.5]
    assert len(tied) == 1
    assert tied[0]["tp"] == 2 and tied[0]["fp"] == 1


def test_04_roc_point_law():
    env, _ = _run([("pos", 0.9), ("pos", 0.3), ("neg", 0.7), ("neg", 0.1)])
    pts = env["roc_points"]
    assert pts[0] == {"fpr": 0.0, "tpr": 0.0, "threshold": None,
                      "tp": 0, "fp": 0}
    assert pts[-1] == {"fpr": 1.0, "tpr": 1.0, "threshold": 0.1,
                       "tp": 2, "fp": 2}
    # monotone non-decreasing fpr and tpr
    assert all(b["fpr"] >= a["fpr"] for a, b in zip(pts, pts[1:]))
    assert all(b["tpr"] >= a["tpr"] for a, b in zip(pts, pts[1:]))
    assert [p["threshold"] for p in pts[1:]] == [0.9, 0.7, 0.3, 0.1]


def test_05_perfect_and_inverted():
    env, _ = _run([("pos", 0.9), ("pos", 0.8), ("neg", 0.3), ("neg", 0.2)])
    assert env["auroc"] == 1.0
    env, _ = _run([("pos", 0.1), ("pos", 0.2), ("neg", 0.9), ("neg", 0.8)])
    assert env["auroc"] == 0.0


def test_06_label_and_score_laws():
    assert _code([("POS", 0.5), ("neg", 0.2)]) is None   # case-insensitive
    assert _code([("maybe", 0.5), ("neg", 0.2)]) == "bad_label"
    assert _code([("pos", "abc"), ("neg", 0.2)]) == "bad_score"
    assert _code([("pos", 1.5), ("neg", 0.2)]) == "bad_score"
    assert _code([("pos", -0.1), ("neg", 0.2)]) == "bad_score"


def test_07_container_laws():
    try:
        m.run("")
    except m.PirocError as exc:
        assert exc.code == "bad_csv"
    else:
        raise AssertionError("bad_csv not raised")
    assert _code("a,b\npos,0.5\n") == "missing_header"
    assert _code("label,score\npos,0.5,extra\n") == "bad_field_count"
    assert _code("label,score\n") == "empty_rows"


def test_08_census_laws():
    assert _code([("neg", 0.5), ("neg", 0.2)]) == "no_positives"
    assert _code([("pos", 0.5), ("pos", 0.2)]) == "no_negatives"


def test_09_all_codes_reachable():
    assert set(m.CODES if hasattr(m, "CODES") else CODES) == set(CODES)
    assert _code("") == "bad_csv"
    assert _code("label,score\npos,0.5\nneg,0.5\n") is None
    assert _code("label,score\npos,0.5\n", min_auroc=1.5) == "bad_min_auroc"
    assert _code("label,score\npos,0.5\n", min_auroc=-0.1) == "bad_min_auroc"
    assert _code("label,score\npos,0.5\n", name="  ") == "bad_name"


def test_10_determinism():
    a1, h1 = _run()
    a2, h2 = _run()
    assert a1 == a2 and h1 == h2


def test_11_verdict_inclusive_law():
    rows = [("pos", 0.9), ("pos", 0.8), ("pos", 0.6), ("pos", 0.3),
            ("neg", 0.7), ("neg", 0.5), ("neg", 0.4), ("neg", 0.1)]
    env, _ = _run(rows, min_auroc=0.75)
    assert env["verdict"] == "PASS" and env["thresholds"]["min_auroc"] == 0.75
    env, _ = _run(rows, min_auroc=0.7501)
    assert env["verdict"] == "FAIL"
    # default 0.60: all-tied doc -> 0.5 -> FAIL
    env, _ = _run([("pos", 0.6), ("pos", 0.6), ("neg", 0.6), ("neg", 0.6)])
    assert env["auroc"] == 0.5 and env["verdict"] == "FAIL"


def test_12_rc_laws():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "fx.csv"
        p.write_text(FIXTURE.read_text())
        assert m.main([str(p)]) == 0
        bad = Path(td) / "bad.csv"
        bad.write_text(_csv([("pos", 0.6), ("pos", 0.6),
                             ("neg", 0.6), ("neg", 0.6)]))
        assert m.main([str(bad)]) == 3
        assert m.main([str(bad), "--fail-on-verdict"]) == 4
        assert m.main([str(Path(td) / "missing.csv")]) == 2
        inv = Path(td) / "inv.csv"
        inv.write_text("label,score\npos,zzz\n")
        assert m.main([str(inv)]) == 2


def test_13_geometry_law():
    assert m.roc_xy(0.0, 0.0) == (56.0, 432.0)
    assert m.roc_xy(1.0, 1.0) == (464.0, 16.0)
    assert m.roc_xy(0.5, 0.5) == (260.0, 224.0)
    assert m.SVG_SIZE == 480.0 and m.PLOT_W == 408.0 and m.PLOT_H == 416.0


def test_14_html_structure():
    env, html = _run()
    assert html.startswith("<!DOCTYPE html>")
    assert "<svg viewBox" in html
    assert "http" not in html                # zero external refs
    assert "<link" not in html and "<script" not in html
    assert 'stroke-dasharray="6 5"' in html  # chance diagonal
    assert "<polyline" in html
    assert "VERDICT: PASS" in html
    assert "<footer>" in html and m.SCHEMA in html
    assert "<th>threshold</th>" in html
    # envelope points == rendered polyline coordinates (law)
    coords = [m.roc_xy(p["fpr"], p["tpr"]) for p in env["roc_points"]]
    assert all("%.1f,%.1f" % xy in html for xy in coords)


def test_15_escaping_law():
    _, html = _run([("pos", 0.9), ("neg", 0.1)],
                   name="inj<b>name</b>")
    assert "inj&lt;b&gt;name&lt;/b&gt;" in html
    assert "<b>name</b>" not in html


def test_16_cli_flags():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "card.html"
        r = subprocess.run([sys.executable, str(FIXTURE.parent /
                          "prompt_injection_roc.py"), str(FIXTURE),
                          "--out", str(out), "--json",
                          "--name", "cli-test-detector"],
                           capture_output=True, text=True)
        assert r.returncode == 0
        env = json.loads(r.stdout)
        assert env["benchmark"] == "cli-test-detector"
        assert out.read_text().startswith("<!DOCTYPE html>")
        assert env["html_sha256"] == __import__("hashlib").sha256(
            out.read_text().encode("utf-8")).hexdigest()


def test_17_runner():
    if os.environ.get("PROMPT_INJECTION_ROC_PINS_CHILD") == "1":
        return
    r = subprocess.run([sys.executable, __file__],
                       capture_output=True, text=True,
                       env=dict(os.environ,
                                PROMPT_INJECTION_ROC_PINS_CHILD="1"))
    assert r.returncode == 0, r.stderr
    assert "17 passed" in r.stdout


def _main():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_")]
    fails = 0
    for t in tests:
        try:
            t()
            print("ok   %s" % t.__name__)
        except AssertionError as exc:
            fails += 1
            print("FAIL %s: %s" % (t.__name__, exc))
    print("%d passed" % (len(tests) - fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(_main())
