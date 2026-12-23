#!/usr/bin/env python3
"""W352 (ft5, 2026-12-23) — pins for tools/check_svg_a11y.py.

Inline-SVG accessibility law (WCAG 1.1.1): a non-decorative inline <svg>
MUST carry role="img" AND an accessible name via <title>, aria-label, or
resolvable aria-labelledby — decorative SVGs (aria-hidden="true") are
exempt (rocketvalidator.com/accessibility-validation/accesslint/0.21/
text-alternatives/svg-img-alt; getwcag.com/en/accessibility-guide/
svg-img-alt; allsvgicons.com/blog/accessible-svg-icons-aria-label-role).
Synthetic fixtures only — tmp_path, NO dogfood paths.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "svg_a11y_w352", ROOT / "tools" / "check_svg_a11y.py")
MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["svg_a11y_w352"] = MOD
_SPEC.loader.exec_module(MOD)

SCHEMA = MOD.SCHEMA
FIXTURE = ROOT / "tools" / "check_svg_a11y_example.html"


def _audit(html):
    return MOD.audit_text("t.html", html)


def _laws(html):
    return [f["law"] for f in _audit(html)["findings"]]


def _wrap(svg, extra=""):
    return ('<!doctype html>\n<html>\n<head><title>Doc title</title></head>\n'
            '<body>\n%s\n%s\n</body>\n</html>\n' % (extra, svg))


def _write(tmp_path, html, name):
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return str(p)


# P1 — fixture census: 7 inline SVGs (1 decorative aria-hidden);
# S1x1 S2x3 S3x1 S4x1 = 6 findings; A1x1 advisory.
def test_p1_fixture_census():
    res = MOD.audit_paths([str(FIXTURE)])
    f = res["files"][0]
    assert res["svgs_total"] == 7
    assert res["decorative_total"] == 1
    assert res["by_law"] == {"S1": 1, "S2": 3, "S3": 1, "S4": 1}
    assert res["advisories"] == {"A1": 1}
    assert f["counts"]["svgs_total"] == 7
    assert f["counts"]["decorative_total"] == 1
    assert len(res["findings"]) == 6


# P2 — the fixture exercises every finding kind.
def test_p2_finding_kinds():
    res = MOD.audit_paths([str(FIXTURE)])
    kinds = {x["kind"] for x in res["files"][0]["findings"]}
    assert kinds == {"svg_missing_role_img", "svg_missing_accessible_name",
                     "svg_title_empty", "svg_labelledby_dangling"}


# P3 — role="img" + non-empty <title> is fully clean.
def test_p3_clean_svg():
    assert _laws(_wrap(
        '<svg role="img" viewBox="0 0 1"><title>Chart</title></svg>')) == []


# P4 — missing role="img" fires S1.
def test_p4_missing_role():
    assert _laws(_wrap(
        '<svg viewBox="0 0 1"><title>Chart</title></svg>')) == ["S1"]


# P5 — role but no name of any kind fires S2.
def test_p5_missing_name():
    assert _laws(_wrap('<svg role="img" viewBox="0 0 1"></svg>')) == ["S2"]


# P6 — empty <title> with an aria name fires S3 only.
def test_p6_empty_title_with_aria_name():
    assert _laws(_wrap(
        '<svg role="img" aria-label="X" viewBox="0 0 1">'
        '<title>   </title></svg>')) == ["S3"]


# P7 — dangling aria-labelledby fires S2 (no name) + S4.
def test_p7_dangling_labelledby():
    assert _laws(_wrap(
        '<svg role="img" aria-labelledby="ghost" viewBox="0 0 1"></svg>'
    )) == ["S2", "S4"]


# P8 — empty <title> with no aria name fires S2 + S3.
def test_p8_empty_title_no_aria_name():
    assert _laws(_wrap(
        '<svg role="img" viewBox="0 0 1"><title>   </title></svg>'
    )) == ["S2", "S3"]


# P9 — aria-label + <title> double name fires A1 advisory only.
def test_p9_double_name_advisory():
    res = _audit(_wrap(
        '<svg role="img" aria-label="X" viewBox="0 0 1">'
        '<title>Y</title></svg>'))
    assert res["findings"] == []
    assert [a["law"] for a in res["advisories"]] == ["A1"]


# P10 — resolvable aria-labelledby + <title> double name fires A1 too.
def test_p10_labelledby_title_double_name(tmp_path):
    html = _wrap('<svg role="img" aria-labelledby="lbl" viewBox="0 0 1">'
                 '<title>Y</title></svg>',
                 extra='<span id="lbl">N</span>')
    res = _audit(html)
    assert res["findings"] == []
    assert [a["law"] for a in res["advisories"]] == ["A1"]


# P11 — decorative aria-hidden="true" is exempt from every law.
def test_p11_decorative_exempt():
    res = _audit(_wrap('<svg aria-hidden="true" viewBox="0 0 1"></svg>'))
    assert res["findings"] == []
    assert res["advisories"] == []
    assert res["counts"]["decorative_total"] == 1


# P12 — aria-label is a valid accessible name.
def test_p12_aria_label_names():
    assert _laws(_wrap(
        '<svg role="img" aria-label="Chart" viewBox="0 0 1"></svg>')) == []


# P13 — resolvable aria-labelledby is a valid accessible name.
def test_p13_labelledby_names():
    assert _laws(_wrap(
        '<svg role="img" aria-labelledby="lbl" viewBox="0 0 1"></svg>',
        extra='<span id="lbl">Chart</span>')) == []


# P14 — multi-id labelledby: one missing id fires S4 naming it.
def test_p14_multi_id_missing(tmp_path):
    res = _audit(_wrap(
        '<svg role="img" aria-labelledby="a b" viewBox="0 0 1"></svg>',
        extra='<span id="a">A</span>'))
    laws = [f["law"] for f in res["findings"]]
    assert laws == ["S2", "S4"]
    s4 = [f for f in res["findings"] if f["law"] == "S4"][0]
    assert "b" in s4["detail"]


# P15 — cross-file findings sort by (file, line, law) and JSON round-trips.
def test_p15_cross_file_sort(tmp_path):
    a = _write(tmp_path, _wrap(
        '<svg viewBox="0 0 1"><title>Chart</title></svg>'), name="a.html")
    b = _write(tmp_path, _wrap(
        '<svg role="img" viewBox="0 0 1"></svg>'), name="b.html")
    res = MOD.audit_paths([b, a])
    keys = [(f["file"], f["line"], f["law"], f["kind"])
            for f in res["findings"]]
    assert keys == sorted(keys)
    assert keys[0][0].endswith("a.html")
    assert keys[-1][0].endswith("b.html")
    blob = json.dumps(res, indent=2, sort_keys=True)
    assert json.loads(blob)["schema"] == SCHEMA


# P16 — render_md is byte-deterministic and carries the header census.
def test_p16_render_md_deterministic():
    res = MOD.audit_paths([str(FIXTURE)])
    md1 = MOD.render_md(res)
    md2 = MOD.render_md(MOD.audit_paths([str(FIXTURE)]))
    assert md1 == md2
    assert "# svg-a11y audit" in md1
    assert "svgs_total: 7" in md1
    assert "decorative_total: 1" in md1
    assert "S1 svg_missing_role_img: 1" in md1
    assert "A1 svg_double_name (advisory): 1" in md1


# P17 — the document <head><title> never names an SVG.
def test_p17_head_title_not_svg_name():
    assert _laws(_wrap('<svg role="img" viewBox="0 0 1"></svg>')) == ["S2"]


# P18 — exit-code law: findings -> 1, clean -> 0, unreadable -> 2
# (read errors win over findings).
def test_p18_exit_codes(tmp_path):
    bad = _write(tmp_path, _wrap(
        '<svg role="img" viewBox="0 0 1"></svg>'), name="bad.html")
    good = _write(tmp_path, _wrap(
        '<svg role="img" aria-label="X" viewBox="0 0 1"></svg>'),
        name="good.html")
    miss = str(tmp_path / "missing.html")
    assert MOD.main([bad, "--json", "--quiet"]) == 1
    assert MOD.main([good, "--json", "--quiet"]) == 0
    assert MOD.main([miss, "--json", "--quiet"]) == 2
    assert MOD.main([bad, miss, "--json", "--quiet"]) == 2
