#!/usr/bin/env python3
"""test_firewall_coverage_heatmap_svg.py — pins for the detector-class x
severity count-matrix heatmap SVG CLI (schema
l3-portfolio/firewall-coverage-heatmap/v1).

15 pins over tools/firewall_coverage_heatmap_svg.py: schema contract,
fail-closed violations, rc laws, count-matrix law (absent pair = zero
cell), duplicate FIRST-wins law, axis order law, ramp law (#0d1b2a ->
#ff9e00, text flip on luminance), totals law, a11y (title/desc first two
children, per-row tooltips), zero-CDN (discrete legend, no url()),
determinism, --out/--json, title override + truncation, dogfood drift.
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
TOOL = REPO / "tools" / "firewall_coverage_heatmap_svg.py"
EXAMPLE = REPO / "tools" / "firewall-coverage-heatmap-example.json"
DOGFOOD = (REPO / "runs" / "firewall-coverage-heatmap"
           / "firewall_coverage_heatmap_svg.svg")

SCHEMA = "l3-portfolio/firewall-coverage-heatmap/v1"
LO_FILL = "#0d1b2a"
HI_FILL = "#ff9e00"
FLIP_TEXT = "#101418"

CELL_RE = re.compile(r'<rect class="fch-cell" x="\d+" y="\d+" width="\d+" '
                     r'height="\d+" rx="3" fill="(#[0-9a-f]{6})"')
ROW_RE = re.compile(r'<g class="fch-row" tabindex="0">\s*<title>(.*?)</title>', re.S)
URL_RE = re.compile(r'https?://[^"\s>]+')


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _mod():
    sys.path.insert(0, str(TOOL.parent))
    import firewall_coverage_heatmap_svg
    return firewall_coverage_heatmap_svg


def _example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _doc(findings, **kw):
    doc = {"schema": SCHEMA, "findings": findings}
    doc.update(kw)
    return doc


def _f(cls, sev, count):
    return {"class": cls, "severity": sev, "count": count}


def test_example_renders_and_is_accessible():
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0, r.stderr
    svg = r.stdout
    assert 'aria-labelledby="fch-title fch-desc"' in svg
    body = svg[svg.index(">") + 1:]
    kids = re.findall(r"<(title|desc|rect|text|g|line|style|circle)\b", body)
    assert kids[0] == "title" and kids[1] == "desc", kids[:4]
    desc = re.search(r'<desc id="fch-desc">(.*?)</desc>', svg, re.S).group(1)
    assert "grand total 10" in desc and "hidden-prompt-injection" in desc


@pytest.mark.parametrize("payload,kind", [
    ({"schema": "wrong/v9", "findings": []}, "bad_schema"),
    ({"schema": SCHEMA}, "findings_missing"),
    ({"schema": SCHEMA, "findings": {}}, "findings_not_list"),
    ({"schema": SCHEMA, "findings": []}, "empty_input"),
    (_doc(["x"]), "bad_record"),
    (_doc([_f("a", "b", "3")]), "bad_count"),
    (_doc([_f("a", "b", 1)], classes="nope"), "bad_axis"),
    (_doc([_f("a", "b", 1)], severities=[3]), "bad_axis"),
])
def test_fail_closed_violations(payload, kind):
    svg, violations = _mod().build_svg(payload)
    assert svg == ""
    assert any(v["kind"] == kind for v in violations), violations
    assert violations == sorted(violations, key=lambda v: (v["row"], v["kind"]))


def test_count_matrix_law_absent_pair_is_zero_cell():
    svg, violations = _mod().build_svg(_doc([
        _f("hip", "high", 2),
        _f("ts", "medium", 1),     # hip x medium and ts x high absent
    ]))
    assert violations == []
    assert len(CELL_RE.findall(svg)) == 4   # 2 rows x 2 cols, zero cells drawn
    assert svg.count(LO_FILL) == 3          # 2 zero cells + low legend swatch
    assert ">0<" in svg                     # direct zero label


def test_duplicate_law_first_wins():
    svg, _ = _mod().build_svg(_doc([
        _f("a", "x", 5), _f("a", "x", 9),
    ]))
    assert ">5<" in svg and ">9<" not in svg


def test_axis_order_laws():
    first_appearance, _ = _mod().build_svg(_doc([
        _f("zeta", "high", 1), _f("alpha", "high", 1),
    ]))
    assert first_appearance.index("zeta") < first_appearance.index("alpha")
    pinned, _ = _mod().build_svg(_doc([
        _f("zeta", "high", 1), _f("alpha", "high", 1),
    ], classes=["alpha", "zeta"]))
    assert pinned.index("alpha") < pinned.index("zeta")


def test_ramp_law_and_text_flip():
    svg, _ = _mod().build_svg(_example())   # counts 1,2,2,2,3 -> max 3
    fills = CELL_RE.findall(svg)
    assert fills.count(HI_FILL) == 1        # the single count-3 cell is max ramp
    assert fills.count(LO_FILL) == 4        # hip-medium, ts-critical, ch-critical, ch-high
    assert svg.count(FLIP_TEXT) == 4        # count-2 (x3) + count-3 (x1) text flips


def test_totals_law():
    svg, _ = _mod().build_svg(_example())
    assert "GRAND TOTAL" in svg
    # row totals 3 / 4 / 5 and column totals 1 / 4 / 5 and grand 10.
    for t in (">3<", ">4<", ">5<", ">1<", ">10<"):
        assert t in svg, t


def test_interactivity_and_zero_cdn():
    svg, _ = _mod().build_svg(_example())
    titles = ROW_RE.findall(svg)
    assert len(titles) == 3
    assert all("total" in t for t in titles)
    assert "<script" not in svg and "<link" not in svg and "xlink:" not in svg
    assert "url(" not in svg                # discrete legend, never a gradient ref
    urls = set(URL_RE.findall(svg))
    assert urls == {"http://www.w3.org/2000/svg"}, urls


def test_max_zero_flat_ramp():
    svg, _ = _mod().build_svg(_doc([_f("a", "x", 0)]))
    fills = CELL_RE.findall(svg)
    assert fills == ["#865c15"]   # max_count 0 -> flat midpoint t=0.5


def test_determinism_and_shuffled_input():
    m = _mod()
    a, _ = m.build_svg(_example())
    b, _ = m.build_svg(_example())
    assert a == b
    ex = _example()
    shuffled = dict(ex, findings=list(reversed(ex["findings"])))
    c, _ = m.build_svg(shuffled)   # pinned axes + unique pairs -> same bytes
    assert a == c


def test_rc_laws_and_out_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert _run(["--input", str(bad)]).returncode == 1
    out = tmp_path / "chart.svg"
    r = _run(["--input", str(EXAMPLE), "--out", str(out), "--json"])
    assert r.returncode == 0, r.stderr
    payload = json.loads(r.stdout)
    data = out.read_text(encoding="utf-8")
    assert payload["bytes"] == len(data.encode("utf-8"))
    assert payload["sha256"] == hashlib.sha256(data.encode("utf-8")).hexdigest()
    assert payload["rows"] == 3
    assert not list(tmp_path.glob("*.svg.tmp"))


def test_title_override_and_truncation(tmp_path):
    out = tmp_path / "chart.svg"
    r = _run(["--input", str(EXAMPLE), "--out", str(out), "--title", "Ovr & <b>"])
    assert r.returncode == 0, r.stderr
    data = out.read_text(encoding="utf-8")
    assert "Ovr &amp; &lt;b&gt;" in data
    long_doc = _doc([_f("c" * 40, "s" * 40, 1)])
    svg2, _ = _mod().build_svg(long_doc)
    assert "\u2026" in svg2


def test_dogfood_byte_equality():
    assert DOGFOOD.exists(), "dogfood render missing — run the CLI on the example"
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0
    assert r.stdout == DOGFOOD.read_text(encoding="utf-8")
