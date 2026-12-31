#!/usr/bin/env python3
"""test_kv_pressure_latency_svg.py — pins for the KV-pressure-vs-latency
scatter SVG CLI (schema l3-portfolio/kv-pressure-latency/v1).

15 pins over tools/kv_pressure_latency_svg.py: schema contract,
fail-closed violations, rc laws, derive law (pressure = 100*used/total),
axis law (quarter ticks), SLO verdict law (above=ACCENT below=GOOD,
no-SLO=all ACCENT), worst-point direct label, a11y (title/desc first two
children, per-point tooltips), interactivity, zero-CDN, determinism,
--out/--json, title override + escape, dogfood drift.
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
TOOL = REPO / "tools" / "kv_pressure_latency_svg.py"
EXAMPLE = REPO / "tools" / "kv-pressure-latency-example.json"
DOGFOOD = REPO / "runs" / "kv-pressure-latency" / "kv_pressure_latency_svg.svg"

SCHEMA = "l3-portfolio/kv-pressure-latency/v1"
GOOD = "#34d399"
ACCENT = "#5b9dff"

CIRCLE_RE = re.compile(
    r'<circle cx="([\d.]+)" cy="([\d.]+)" r="4.5" fill="(#[0-9a-f]{6})"/>')
PT_RE = re.compile(r'<g class="kpl-pt" tabindex="0">\s*<title>(.*?)</title>', re.S)
URL_RE = re.compile(r'https?://[^"\s>]+')


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _mod():
    sys.path.insert(0, str(TOOL.parent))
    import kv_pressure_latency_svg
    return kv_pressure_latency_svg


def _example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _doc(points, **kw):
    doc = {"schema": SCHEMA, "points": points}
    doc.update(kw)
    return doc


def _pt(pid, used=4.0, total=8.0, lat=1000.0, ttft=None):
    p = {"id": pid, "kv_used": used, "kv_total": total, "latency_ms": lat}
    if ttft is not None:
        p["ttft_ms"] = ttft
    return p


def test_example_renders_and_is_accessible():
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0, r.stderr
    svg = r.stdout
    assert 'aria-labelledby="kpl-title kpl-desc"' in svg
    body = svg[svg.index(">") + 1:]
    kids = re.findall(r"<(title|desc|rect|text|g|line|style|circle)\b", body)
    assert kids[0] == "title" and kids[1] == "desc", kids[:4]
    desc = re.search(r'<desc id="kpl-desc">(.*?)</desc>', svg, re.S).group(1)
    assert "r01" in desc and "r14" in desc   # desc truncates with … past r14


@pytest.mark.parametrize("payload,kind", [
    ({"schema": "wrong/v9", "points": []}, "bad_schema"),
    ({"schema": SCHEMA}, "points_missing"),
    ({"schema": SCHEMA, "points": {}}, "points_not_list"),
    ({"schema": SCHEMA, "points": []}, "empty_points"),
    (_doc([{"kv_used": 1, "kv_total": 2, "latency_ms": 5}]), "point_missing_id"),
    (_doc([_pt("a", total=0)]), "point_kv_bad"),
    (_doc([_pt("a", lat="x")]), "point_latency_not_numeric"),
    (_doc([_pt("a")], slo_ms=-5), "bad_slo"),
])
def test_fail_closed_violations(payload, kind):
    svg, violations = _mod().build_svg(payload)
    assert svg == ""
    assert any(v["kind"] == kind for v in violations), violations
    assert violations == sorted(violations, key=lambda v: (v["row"], v["kind"]))


def test_derive_law_pressure_from_kv_fields():
    svg, _ = _mod().build_svg(_doc([
        _pt("a", used=2.0, total=8.0),   # 25%
        _pt("b", used=7.0, total=8.0),   # 87.5%
    ]))
    assert "25.0%" in svg and "87.5%" in svg
    xs = [float(m.group(1)) for m in CIRCLE_RE.finditer(svg)]
    assert len(xs) == 2 and xs[0] < xs[1]  # higher pressure -> further right


def test_axis_law_quarter_ticks():
    svg, _ = _mod().build_svg(_example())
    for tick in (">0%<", ">25%<", ">50%<", ">75%<", ">100%<"):
        assert tick in svg, tick


def test_slo_verdict_law():
    svg, _ = _mod().build_svg(_example())   # slo_ms 4000
    fills = [m.group(3) for m in CIRCLE_RE.finditer(svg)]
    assert len(fills) == 16
    assert fills[0] == GOOD    # r01 1018.1 ms < 4000
    assert fills[8] == ACCENT  # r09 7763.2 ms > 4000
    assert 'stroke-dasharray="6 4"' in svg  # the SLO line itself


def test_no_slo_all_accent_no_dash():
    svg, _ = _mod().build_svg(_doc([_pt("a"), _pt("b", lat=9000)]))
    fills = [m.group(3) for m in CIRCLE_RE.finditer(svg)]
    assert fills and all(f == ACCENT for f in fills)
    assert 'stroke-dasharray="6 4"' not in svg


def test_worst_point_direct_label():
    svg, _ = _mod().build_svg(_example())
    m = re.search(r'<text[^>]*>(r09 [^<]*)</text>', svg)
    assert m, "worst point not directly labelled"
    assert "7763.2" in m.group(1) and "85.9%" in m.group(1)
    # ties -> FIRST wins
    svg2, _ = _mod().build_svg(_doc([_pt("x", lat=500), _pt("y", lat=500)]))
    assert re.search(r"<text[^>]*>x 500", svg2)


def test_interactivity_and_zero_cdn():
    svg, _ = _mod().build_svg(_example())
    titles = PT_RE.findall(svg)
    assert len(titles) == 16
    assert "r01" in titles[0]
    assert any("z04" in t for t in titles)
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


def test_rc_laws_and_out_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("[1,2]", encoding="utf-8")   # valid JSON, not a dict
    assert _run(["--input", str(bad)]).returncode == 2
    out = tmp_path / "chart.svg"
    r = _run(["--input", str(EXAMPLE), "--out", str(out), "--json"])
    assert r.returncode == 0, r.stderr
    payload = json.loads(r.stdout)
    data = out.read_text(encoding="utf-8")
    assert payload["bytes"] == len(data.encode("utf-8"))
    assert payload["sha256"] == hashlib.sha256(data.encode("utf-8")).hexdigest()
    assert payload["rows"] == 16
    assert not list(tmp_path.glob("*.svg.tmp"))


def test_title_override_and_escape(tmp_path):
    out = tmp_path / "chart.svg"
    r = _run(["--input", str(EXAMPLE), "--out", str(out), "--title", "T&<t>"])
    assert r.returncode == 0, r.stderr
    data = out.read_text(encoding="utf-8")
    assert "T&amp;&lt;t&gt;" in data


def test_escape_in_point_ids():
    svg, _ = _mod().build_svg(_doc([_pt("a<b>&c")]))
    assert "a&lt;b&gt;&amp;c" in svg


def test_dogfood_byte_equality():
    assert DOGFOOD.exists(), "dogfood render missing — run the CLI on the example"
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0
    assert r.stdout == DOGFOOD.read_text(encoding="utf-8")
