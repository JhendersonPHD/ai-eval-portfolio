#!/usr/bin/env python3
"""test_eval_difficulty_stacked_bars_pins.py — 24 pins for
eval_difficulty_stacked_bars.py (wave 206).

Law-side pins (schema, zero-CDN, determinism, envelope totals/shares/extremes,
bar/segment/grid/legend counts, a11y triad, escape law, in-segment label
threshold law, dark theme, axis, error tokens, bytes/sha, share-sum, snippet,
quiet, receipt, dogfood drift, footer) + fail-closed validation pins.
Harness mirrors the w204/w205 pin suites (importlib module load, subprocess
CLI runs, _tmp/_mut fixtures).
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "eval_difficulty_stacked_bars.py"
EXAMPLE = ROOT / "tools" / "eval_difficulty_stacked_bars_example.json"
RUNS = ROOT / "runs" / "eval-difficulty-stacked-bars"


def _tool():
    spec = importlib.util.spec_from_file_location("edb_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def doc():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _mut(d, **kw):
    d2 = json.loads(json.dumps(d))
    d2.update(kw)
    return d2


def _tmp(tmp_path, d):
    p = tmp_path / "doc.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def run(*args):
    return subprocess.run([sys.executable, str(TOOL)] + list(args),
                          capture_output=True, text=True, cwd=str(ROOT))


def render_doc(d=None):
    return _tool().render(d if d is not None else doc())


def env_of(d=None):
    return _tool().build_envelope(d if d is not None else doc())


def html_of(d=None):
    dd = d if d is not None else doc()
    return _tool().wrap_html(render_doc(dd), dd["title"])


# ---------------------------------------------------------------- law pins

def test_pin01_schema_and_title():
    env = env_of()
    html = html_of()
    assert env["schema"] == "l3-portfolio/eval-difficulty-stacked-bars/v1"
    assert "<title>Eval Difficulty &amp; Splits &lt;v1&gt;</title>" in html


def test_pin02_zero_cdn_law():
    html = html_of()
    for law in ("<link", "src=", "@import", "http"):
        assert law not in html, law
    assert "xmlns" not in html


def test_pin03_determinism_law():
    assert render_doc() == render_doc()
    assert html_of() == html_of()


def test_pin04_envelope_counts():
    env = env_of()
    assert env["n_suites"] == 4
    assert env["n_tiers"] == 3
    assert env["total_items"] == 162


def test_pin05_suite_and_tier_totals():
    env = env_of()
    got = [(st["suite"], st["total"]) for st in env["suite_totals"]]
    assert got == [("reasoning", 50), ("coding", 50), ("safety", 30),
                   ("search", 32)]
    assert env["tier_totals"] == {"easy": 56, "medium": 81, "hard": 25}


def test_pin06_extremes_law():
    env = env_of()
    assert env["largest_suite"] == "reasoning"   # first-max tie vs coding
    assert env["smallest_suite"] == "safety"
    assert env["max_total"] == 50


def test_pin07_share_pct_law():
    env = env_of()
    segs = env["suite_totals"][0]["segments"]
    assert [s["share_pct"] for s in segs] == [24.0, 60.0, 16.0]
    assert [s["tier"] for s in segs] == ["easy", "medium", "hard"]


def test_pin08_bar_count_law():
    html = html_of()
    assert html.count("edb-bar-") == 4


def test_pin09_segment_count_law():
    html = html_of()
    assert html.count("edb-seg-") == 12


def test_pin10_gridline_law():
    html = html_of()
    assert html.count("edb-grid-") == 5
    assert '>12.5</text>' in html and '>37.5</text>' in html
    assert '>50</text>' in html


def test_pin11_legend_law():
    html = html_of()
    assert html.count("edb-lg-") == 3
    for law in ("easy (56)", "medium (81)", "hard (25)"):
        assert law in html, law


def test_pin12_a11y_triad_law():
    html = html_of()
    assert 'aria-labelledby="edb-t-0 edb-d-0"' in html
    assert '<title id="edb-t-0">' in html
    assert '<desc id="edb-d-0">' in html
    assert 'reasoning: 12 easy, 30 medium, 8 hard; total 50.' in html
    assert 'Tier totals: easy 56, medium 81, hard 25.' in html
    assert 'role="img"' in html


def test_pin13_escape_law():
    html = html_of()
    assert "Eval Difficulty &amp; Splits &lt;v1&gt;" in html
    assert "Eval Difficulty & Splits <v1>" not in html
    d = _mut(doc())
    d["suites"][2]["name"] = "safety <x> & y"
    h2 = html_of(d)
    assert "safety &lt;x&gt; &amp; y" in h2
    assert "safety <x> & y" not in h2


def test_pin14_segment_label_threshold_law():
    # search hard = 2 -> 13.6px < 16 -> NO in-segment label (desc carries it)
    html = html_of()
    assert html.count('class="edb-segcount"') == 11
    d = _mut(doc())
    d["suites"][3]["counts"]["hard"] = 16   # 108.8px >= 16 -> labelled
    h2 = html_of(d)
    assert h2.count('class="edb-segcount"') == 12


def test_pin15_dark_theme_law():
    html = html_of()
    assert "background:#0d1117" in html
    assert 'fill="#0d1117"' in html          # canvas rect
    assert ".edb-segcount{font:600 10px system-ui,sans-serif;fill:#0d1117" \
        in html


def test_pin16_axis_and_suite_labels_law():
    html = html_of()
    assert "edb-base" in html
    assert html.count('class="edb-suite"') == 4
    for name in ("reasoning", "coding", "safety", "search"):
        assert ">%s</text>" % name in html


def test_pin17_error_law(tmp_path):
    cases = [
        ([], "bad_schema"),
        (_mut(doc(), tiers=[]), "no_tiers"),
        (_mut(doc(), suites=[]), "no_suites"),
        (_mut(doc(), suites=[{"name": "z", "counts": {"easy": 0, "medium": 0,
                                                       "hard": 0}}]),
         "empty_suite"),
        (_mut(doc(), suites=[{"name": "z",
                              "counts": {"easy": 1, "weird": 2}}]),
         "bad_tier"),
        (_mut(doc(), suites=[{"name": "z", "counts": {"easy": -1}}]),
         "bad_counts"),
        (_mut(doc(), tiers=[{"name": "a", "color": "#3fb950"},
                            {"name": "b", "color": "#3fb950"}]),
         "bad_colors"),
        (_mut(doc(), suites=[{"name": "reasoning", "counts": {"easy": 1}},
                             {"name": "reasoning", "counts": {"easy": 2}}]),
         "duplicate_suite"),
        (_mut(doc(), tiers=[{"name": "easy", "color": "#3fb950"},
                            {"name": "easy", "color": "#f85149"}]),
         "duplicate_tier"),
    ]
    for d, want in cases:
        r = run(str(_tmp(tmp_path, d)))
        assert r.returncode == 3, want
        assert want in r.stderr, (want, r.stderr)


def test_pin18_bytes_sha_law():
    r = run(str(EXAMPLE), "--json")
    env = json.loads(r.stdout)
    html = html_of()
    blob = html.encode("utf-8")
    assert env["html_bytes"] == len(blob)
    assert env["html_sha256"] == hashlib.sha256(blob).hexdigest()

def test_pin19_share_sum_law():
    env = env_of()
    for st in env["suite_totals"]:
        s = sum(seg["share_pct"] for seg in st["segments"])
        assert abs(s - 100.0) <= 0.31, (st["suite"], s)


def test_pin20_snippet_law():
    r = run(str(EXAMPLE), "--snippet")
    assert r.returncode == 0
    assert r.stdout.startswith("<svg")
    assert r.stdout.count("<svg") == 1 and r.stdout.count("</svg>") == 1
    assert "<!doctype" not in r.stdout


def test_pin21_quiet_law():
    r = run(str(EXAMPLE), "--quiet")
    assert r.returncode == 0
    assert r.stdout == ""


def test_pin22_receipt_law(tmp_path):
    r = run(str(EXAMPLE), "--out", str(tmp_path / "o"), "--json")
    assert r.returncode == 0
    assert "edb: wrote" in r.stderr
    assert (tmp_path / "o" / "preview.html").exists()
    assert (tmp_path / "o" / "results.json").exists()
    env = json.loads((tmp_path / "o" / "results.json").read_text())
    assert env["total_items"] == 162


@pytest.mark.skipif(not (RUNS / "preview.html").exists(),
                    reason="dogfood not run yet")
def test_pin23_dogfood_drift_law():
    on_disk = (RUNS / "preview.html").read_text(encoding="utf-8")
    assert on_disk == html_of()


def test_pin24_footer_law():
    html = html_of()
    assert "eval-difficulty-stacked-bars v1" in html
    assert "zero-CDN single file" in html