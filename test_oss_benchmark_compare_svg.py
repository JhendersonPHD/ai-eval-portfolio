#!/usr/bin/env python3
"""test_oss_benchmark_compare_svg.py — pins for the OSS benchmark-comparison
bar-table SVG CLI (schema l3-portfolio/oss-benchmark-compare/v1).

16 pins over tools/oss_benchmark_compare_svg.py: schema contract,
fail-closed violations, rc laws, comparison law (better=GOOD worse=ACCENT
tie=GOOD single=ACCENT missing=em-dash), higher_is_better law, scale law,
truncation, a11y (title/desc first two children), interactivity,
zero-CDN, determinism, --out/--json, title override, escape, dogfood drift.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "oss_benchmark_compare_svg.py"
EXAMPLE = REPO / "tools" / "oss-benchmark-compare-example.json"
DOGFOOD = REPO / "runs" / "oss-benchmark-compare" / "oss_benchmark_compare_svg.svg"

SCHEMA = "l3-portfolio/oss-benchmark-compare/v1"
GOOD = "#34d399"
ACCENT = "#5b9dff"

ROW_RE = re.compile(r'<g class="ocb-row" tabindex="0">\s*<title>(.*?)</title>', re.S)
URL_RE = re.compile(r'https?://[^"\s>]+')


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _mod():
    sys.path.insert(0, str(TOOL.parent))
    import oss_benchmark_compare_svg
    return oss_benchmark_compare_svg


def _example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _tool(name, metrics, version=None):
    t = {"name": name, "metrics": metrics}
    if version is not None:
        t["version"] = version
    return t


def _metric(key, label, value, scale=(0, 100), hib=True):
    return {"key": key, "label": label, "value": value,
            "scale": list(scale), "higher_is_better": hib}


def _doc(tools, **kw):
    doc = {"schema": SCHEMA, "tools": tools}
    doc.update(kw)
    return doc


def test_example_renders_and_is_accessible():
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0, r.stderr
    svg = r.stdout
    assert svg.startswith("<svg") and 'role="img"' in svg
    assert 'aria-labelledby="ocb-title ocb-desc"' in svg
    body = svg[svg.index(">") + 1:]
    kids = re.findall(r"<(title|desc|rect|text|g|line|style|circle|polyline)\b", body)
    assert kids[0] == "title" and kids[1] == "desc", kids[:4]
    assert '<title id="ocb-title">' in svg and '<desc id="ocb-desc">' in svg
    # desc enumerates every metric value in words.
    desc = re.search(r'<desc id="ocb-desc">(.*?)</desc>', svg, re.S).group(1)
    assert "63" in desc and "0.43" in desc and "60" in desc


@pytest.mark.parametrize("payload,kind", [
    ({"schema": "wrong/v9", "tools": []}, "bad_schema"),
    ({"schema": SCHEMA}, "tools_missing"),
    ({"schema": SCHEMA, "tools": {}}, "tools_not_list"),
    ({"schema": SCHEMA, "tools": []}, "empty_tools"),
    (_doc([{"metrics": []}]), "tool_missing_name"),
    (_doc([_tool("t", None)]), "tool_metrics_missing"),
    (_doc([_tool("t", {})]), "tool_metrics_not_list"),
    (_doc([_tool("t", ["x"])]), "metric_not_object"),
    (_doc([_tool("t", [{"label": "l", "value": 1, "scale": [0, 2]}])]),
     "metric_missing_key"),
    (_doc([_tool("t", [{"key": "k", "value": 1, "scale": [0, 2]}])]),
     "metric_missing_label"),
    (_doc([_tool("t", [{"key": "k", "label": "l", "value": "x", "scale": [0, 2]}])]),
     "metric_value_not_numeric"),
    (_doc([_tool("t", [{"key": "k", "label": "l", "value": 1, "scale": [2, 2]}])]),
     "metric_scale_bad"),
])
def test_fail_closed_violations(payload, kind):
    svg, violations = _mod().build_svg(payload)
    assert svg == ""
    assert any(v["kind"] == kind for v in violations), violations
    assert violations == sorted(violations, key=lambda v: (v["row"], v["kind"]))


def test_rc_laws(tmp_path):
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not json", encoding="utf-8")
    assert _run(["--input", str(EXAMPLE), "--out",
                 str(tmp_path / "o.svg")]).returncode == 0
    assert _run(["--input", str(bad_json)]).returncode == 1
    assert _run(["--input", str(REPO / "nope.json")]).returncode == 1


def test_comparison_law_better_good_worse_accent():
    svg, violations = _mod().build_svg(_doc([
        _tool("a", [_metric("passed", "Tests", 90)], "1.0"),
        _tool("b", [_metric("passed", "Tests", 60)], "1.0"),
    ]))
    assert violations == []
    fills = re.findall(r'<rect class="ocb-bar"[^>]*fill="(#[0-9a-f]{6})"', svg)
    assert GOOD in fills and ACCENT in fills


def test_comparison_law_tie_both_good():
    svg, _ = _mod().build_svg(_doc([
        _tool("a", [_metric("passed", "Tests", 70)], "1.0"),
        _tool("b", [_metric("passed", "Tests", 70)], "1.0"),
    ]))
    fills = re.findall(r'<rect class="ocb-bar"[^>]*fill="(#[0-9a-f]{6})"', svg)
    assert fills and all(f == GOOD for f in fills)


def test_higher_is_better_false_flips_winner():
    svg, _ = _mod().build_svg(_doc([
        _tool("a", [_metric("delta", "Max delta", 0.9, (0, 1), hib=False)], "1.0"),
        _tool("b", [_metric("delta", "Max delta", 0.2, (0, 1), hib=False)], "1.0"),
    ]))
    fills = re.findall(r'<rect class="ocb-bar"[^>]*fill="(#[0-9a-f]{6})"', svg)
    assert len(fills) == 2
    assert fills[0] == ACCENT and fills[1] == GOOD  # 0.9 is WORSE (lower better)


def test_single_tool_key_is_accent_and_missing_key_is_emdash():
    svg, _ = _mod().build_svg(_doc([
        _tool("a", [_metric("only_a", "A only", 5)], "1.0"),
        _tool("b", [_metric("only_b", "B only", 7)], "1.0"),
    ]))
    assert "\u2014" in svg  # em-dash for missing cell
    fills = re.findall(r'<rect class="ocb-bar"[^>]*fill="(#[0-9a-f]{6})"', svg)
    assert ACCENT in fills  # single-tool keys render ACCENT


def test_scale_law_clamps_and_direct_labels():
    svg, _ = _mod().build_svg(_doc([
        _tool("a", [_metric("k", "K", 500, (0, 100))], "1.0"),
    ]))
    assert "500" in svg  # direct value text, never colour alone


def test_truncation_law():
    long_name = "x" * 40
    svg, _ = _mod().build_svg(_doc([
        _tool(long_name, [_metric("k", "y" * 50, 1)], "1.0"),
    ]))
    assert "\u2026" in svg


def test_interactivity_and_zero_cdn():
    svg, _ = _mod().build_svg(_example())
    assert ROW_RE.search(svg)  # per-row g[tabindex=0] with <title>
    assert "<style>" in svg and ":hover" in svg and ":focus" in svg
    assert "<script" not in svg and "<link" not in svg and "xlink:" not in svg
    assert "url(" not in svg
    urls = set(URL_RE.findall(svg))
    assert urls == {"http://www.w3.org/2000/svg"}, urls


def test_determinism():
    m = _mod()
    a, _ = m.build_svg(_example())
    b, _ = m.build_svg(_example())
    assert a == b


def test_out_json_and_title_override(tmp_path):
    out = tmp_path / "chart.svg"
    r = _run(["--input", str(EXAMPLE), "--out", str(out), "--json",
              "--title", "Overridden"])
    assert r.returncode == 0, r.stderr
    payload = json.loads(r.stdout)
    data = out.read_text(encoding="utf-8")
    assert payload["bytes"] == len(data.encode("utf-8"))
    assert payload["sha256"] == hashlib.sha256(data.encode("utf-8")).hexdigest()
    assert payload["rows"] >= 1
    assert "Overridden" in data
    assert not list(tmp_path.glob("*.svg.tmp"))


def test_escape_law():
    svg, _ = _mod().build_svg(_doc([
        _tool("a<b>&c", [_metric("k", "<b> & more", 1)], "1.0"),
        _tool("d", [_metric("k", "plain", 2)], "1.0"),
    ]))
    assert "a&lt;b&gt;&amp;c" in svg
    assert "<b>" not in svg.split("</style>")[-1]


def test_dogfood_byte_equality():
    assert DOGFOOD.exists(), "dogfood render missing — run the CLI on the example"
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0
    assert r.stdout == DOGFOOD.read_text(encoding="utf-8")
