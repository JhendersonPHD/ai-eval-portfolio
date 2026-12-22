#!/usr/bin/env python3
"""Pins for tools/prompt_leakage_report_html.py (w280 prompt-leakage audit HTML CLI).

Schema l3-portfolio/prompt-leakage-report/v1: synthetic train-vs-eval n-gram
overlap COUNTS (not raw text) -> accessible dark-theme HTML audit sheet,
zero external CDN. Laws pinned here:

  ROW-ORDER     rows render in input order (never re-sorted)
  NGRAM-SHAPE   every ngram has exactly n_gram_size whitespace tokens
  LEAK-PCT      per-row leakage = 100 * min(train, eval) / eval (eval==0 -> 0.0)
  SCORE         overall = 100 * sum(min) / sum(eval); sum(eval)==0 -> fail-closed
  VERDICT       >= 35.0 HIGH LEAKAGE / >= 15.0 MODERATE / else LOW (>= law)
  PROGRESS      per-row bar width = "%.1f%%" of leak pct
  ESCAPE        html.escape every text node + attr
  ACCESSIBILITY <caption> + th scope="col" x5 + aria-hidden bars
  ZERO-CDN      no <script>/<link>/src=/href="http
  PRINT         @media print + print-color-adjust: exact + paper inversion
  rc 0/1/2, --out atomic + receipt, --json payload-only, deterministic bytes
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "prompt_leakage_report_html.py"
EXAMPLE = ROOT / "tools" / "prompt_leakage_report_example.json"
DOGFOOD = ROOT / "runs" / "prompt-leakage-report" / "report.html"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, cwd=ROOT, timeout=60,
    )


def render(payload: dict) -> subprocess.CompletedProcess:
    path = Path("/tmp") / "w280_pin_input.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return run(str(path))


EXAMPLE_PAYLOAD = {
    "title": "Prompt-leakage audit — H3 eval suite",
    "n_gram_size": 4,
    "rows": [
        {"ngram": "the quick brown fox", "train_count": 12, "eval_count": 9},
        {"ngram": "a train travels ninety", "train_count": 3, "eval_count": 9},
        {"ngram": "benchmark contamination survey llm", "train_count": 0, "eval_count": 4},
        {"ngram": "eval only phrase here", "train_count": 0, "eval_count": 0},
    ],
}


# ---------------------------------------------------------------- pins

def test_example_schema_and_h1():
    r = render(EXAMPLE_PAYLOAD)
    assert r.returncode == 0, r.stderr
    html = r.stdout
    assert html.startswith("<!DOCTYPE html>")
    assert 'lang="en"' in html
    assert "<h1>Prompt-leakage audit — H3 eval suite</h1>" in html
    assert "l3-portfolio/prompt-leakage-report/v1" in html


def test_row_order_law():
    rows = [
        {"ngram": "zzz yyy xxx www", "train_count": 1, "eval_count": 5},
        {"ngram": "aaa bbb ccc ddd", "train_count": 5, "eval_count": 5},
        {"ngram": "mmm nnn ooo ppp", "train_count": 2, "eval_count": 5},
    ]
    html = render({"title": "order", "rows": rows}).stdout
    order = [html.index("zzz"), html.index("aaa"), html.index("mmm")]
    assert order == sorted(order), "rows must render in input order"


def test_leak_pct_and_progress_width():
    rows = [
        {"ngram": "aa bb cc dd", "train_count": 12, "eval_count": 9},   # 100.0
        {"ngram": "aa bb cc ee", "train_count": 3, "eval_count": 9},    # 33.3
        {"ngram": "aa bb cc ff", "train_count": 0, "eval_count": 4},    # 0.0
        {"ngram": "aa bb cc gg", "train_count": 7, "eval_count": 0},    # 0.0 (eval 0)
    ]
    html = render({"title": "pct", "rows": rows}).stdout
    assert 'width:100.0%;' in html
    assert 'width:33.3%;' in html
    assert 'width:0.0%;' in html
    assert html.count('width:0.0%;') == 2


def test_verdict_laws():
    # LOW: score < 15  -> min sum 3 / eval sum 41
    lo = [{"ngram": "a b c d", "train_count": 3, "eval_count": 41}]
    r = render({"title": "low", "rows": lo})
    assert "LOW" in r.stdout and "MODERATE" not in r.stdout and "HIGH" not in r.stdout
    # MODERATE: 15 <= score < 35 -> 7/20 = 35.0? no: 7/40=17.5
    md = [{"ngram": "a b c d", "train_count": 7, "eval_count": 40}]
    r = render({"title": "md", "rows": md})
    assert "MODERATE" in r.stdout and "LOW" not in r.stdout
    # HIGH: >= 35 -> 14/40 = 35.0 (>= law, boundary inclusive)
    hi = [{"ngram": "a b c d", "train_count": 14, "eval_count": 40}]
    r = render({"title": "hi", "rows": hi})
    assert "HIGH LEAKAGE" in r.stdout
    assert "35.0%" in r.stdout


def test_score_math():
    rows = [
        {"ngram": "a b c d", "train_count": 12, "eval_count": 9},   # min 9
        {"ngram": "e f g h", "train_count": 3, "eval_count": 9},    # min 3
        {"ngram": "i j k l", "train_count": 0, "eval_count": 4},    # min 0
        {"ngram": "m n o p", "train_count": 7, "eval_count": 0},    # min 0
    ]
    r = render({"title": "math", "rows": rows})
    # sum(min)=12, sum(eval)=22 -> 54.545..% -> "54.5%"
    assert "54.5%" in r.stdout
    assert "HIGH LEAKAGE" in r.stdout


def test_ngram_shape_law():
    ok = [{"ngram": "a b c d", "train_count": 1, "eval_count": 1}]
    assert render({"title": "s", "rows": ok}).returncode == 0
    bad = [{"ngram": "a b c", "train_count": 1, "eval_count": 1}]
    r = render({"title": "s", "rows": bad})
    assert r.returncode == 1 and "ngram-shape" in r.stderr
    # explicit n_gram_size honored
    r = render({"title": "s", "n_gram_size": 3, "rows": bad})
    assert r.returncode == 0, r.stderr
    # double space / leading space still tokenizes on whitespace
    r = render({"title": "s", "rows": [{"ngram": " a  b  c d ", "train_count": 1, "eval_count": 1}]})
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("kind", [
    "bad-json",
    "missing-title",
    "empty-title",
    "missing-rows",
    "empty-rows",
    "row-not-dict",
    "missing-ngram",
    "empty-ngram",
    "dup-ngram",
    "bool-count",
    "negative-count",
    "ngram-shape",
    "eval-zero-total",
    "bad-note",
])
def test_fail_closed_kinds(kind):
    good = {"title": "t", "rows": [{"ngram": "a b c d", "train_count": 1, "eval_count": 2}]}
    cases = {
        "bad-json": ("raw", "{oops"),
        "missing-title": ("mut", lambda d: d.pop("title")),
        "empty-title": ("mut", lambda d: d.update(title="   ")),
        "missing-rows": ("mut", lambda d: d.pop("rows")),
        "empty-rows": ("mut", lambda d: d.update(rows=[])),
        "row-not-dict": ("mut", lambda d: d.update(rows=["nope"])),
        "missing-ngram": ("mut", lambda d: d.update(rows=[{"train_count": 1, "eval_count": 2}])),
        "empty-ngram": ("mut", lambda d: d.update(rows=[{"ngram": "  ", "train_count": 1, "eval_count": 2}])),
        "dup-ngram": ("mut", lambda d: d.update(rows=[
            {"ngram": "a b c d", "train_count": 1, "eval_count": 2},
            {"ngram": "a b c d", "train_count": 3, "eval_count": 4}])),
        "bool-count": ("mut", lambda d: d.update(rows=[
            {"ngram": "a b c d", "train_count": True, "eval_count": 2}])),
        "negative-count": ("mut", lambda d: d.update(rows=[
            {"ngram": "a b c d", "train_count": -1, "eval_count": 2}])),
        "ngram-shape": ("mut", lambda d: d.update(rows=[
            {"ngram": "a b", "train_count": 1, "eval_count": 2}])),
        "eval-zero-total": ("mut", lambda d: d.update(rows=[
            {"ngram": "a b c d", "train_count": 5, "eval_count": 0}])),
        "bad-note": ("mut", lambda d: d.update(rows=[
            {"ngram": "a b c d", "train_count": 1, "eval_count": 2, "note": 7}])),
    }
    how, val = cases[kind]
    if how == "raw":
        path = Path("/tmp") / "w280_pin_fail.json"
        path.write_text(val, encoding="utf-8")
        r = run(str(path))
    else:
        d = json.loads(json.dumps(good))
        val(d)
        r = render(d)
    assert r.returncode == 1, (kind, r.stdout[:120], r.stderr[:200])
    assert kind in r.stderr


def test_single_zero_eval_row_ok():
    # per-row eval 0 renders leak 0.0 (not fail-closed); only ALL-zero fails
    rows = [
        {"ngram": "a b c d", "train_count": 4, "eval_count": 6},
        {"ngram": "e f g h", "train_count": 9, "eval_count": 0},
    ]
    r = render({"title": "z", "rows": rows})
    assert r.returncode == 0, r.stderr
    assert 'width:0.0%;' in r.stdout


def test_escape_law():
    rows = [{"ngram": "<b>leak</b> & co here", "train_count": 2, "eval_count": 2,
             "note": 'he said "hi" <x>'}]
    html = render({"title": "A & B <c>", "rows": rows}).stdout
    assert "<b>leak</b>" not in html
    assert "&lt;b&gt;leak&lt;/b&gt; &amp; co" in html
    assert "A &amp; B &lt;c&gt;" in html


def test_zero_cdn_law():
    html = render(EXAMPLE_PAYLOAD).stdout
    assert "<script" not in html
    assert "<link" not in html
    assert "src=" not in html
    assert 'href="http' not in html


def test_determinism_and_no_footer_clock():
    a = render(EXAMPLE_PAYLOAD).stdout
    b = render(EXAMPLE_PAYLOAD).stdout
    assert a == b
    m = re.search(r"<footer[^>]*>(.*?)</footer>", a, re.S)
    assert m and ":" not in m.group(1) or "T" not in (m.group(1) if m else "")
    assert "prompt_leakage_report_html.py" in a


def test_accessibility_law():
    html = render(EXAMPLE_PAYLOAD).stdout
    assert "<caption>" in html
    assert html.count('scope="col"') == 5
    assert 'aria-hidden="true"' in html
    assert "<table" in html and "</table>" in html


def test_rc_laws():
    assert run().returncode == 2                      # no input -> argparse
    assert run(str(EXAMPLE), "--nonexistent-flag").returncode == 2
    assert run(str(EXAMPLE)).returncode == 0


def test_out_atomic_receipt():
    out = Path("/tmp") / "w280_pin_out" / "report.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    r = run(str(EXAMPLE), "--out", str(out))
    assert r.returncode == 0, r.stderr
    assert out.exists()
    assert f"wrote {out}" in r.stdout and "(%d bytes)" % len(out.read_bytes()) in r.stdout
    # law: --out file bytes == stdout bytes of the no---out render; receipt on stdout
    assert out.read_text(encoding="utf-8") == run(str(EXAMPLE)).stdout


def test_json_payload_only():
    r = run(str(EXAMPLE), "--json")
    assert r.returncode == 0, r.stderr
    payload = json.loads(r.stdout)
    assert payload["schema"] == "l3-portfolio/prompt-leakage-report/v1"
    assert set(payload) == {"schema", "title", "rows", "total_eval",
                            "score_pct", "verdict", "bytes"}
    assert "<html" not in r.stdout
    assert payload["rows"] == 4 and payload["total_eval"] == 22


def test_title_override():
    r = run(str(EXAMPLE), "--title", "Recruiter view")
    assert r.returncode == 0, r.stderr
    assert "<h1>Recruiter view</h1>" in r.stdout
    assert "<h1>Prompt-leakage audit" not in r.stdout


def test_print_css_law():
    html = render(EXAMPLE_PAYLOAD).stdout
    assert "@media print" in html
    assert "print-color-adjust: exact" in html
    assert "#0d1117" in html  # screen dark palette present


def test_example_and_dogfood_drift():
    assert EXAMPLE.exists(), EXAMPLE
    # example payload parity is pinned in test_example_payload_matches_pins
    r = run(str(EXAMPLE))
    assert r.returncode == 0, r.stderr
    assert DOGFOOD.exists(), "dogfood runs/prompt-leakage-report/report.html missing"
    assert DOGFOOD.read_bytes() == r.stdout.encode("utf-8")


def test_example_payload_matches_pins():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert payload["title"] == EXAMPLE_PAYLOAD["title"]
    assert payload["rows"] == EXAMPLE_PAYLOAD["rows"]
