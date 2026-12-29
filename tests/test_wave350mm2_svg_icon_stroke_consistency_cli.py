#!/usr/bin/env python3
"""W350 offline tests for svg_icon_stroke_consistency_cli.py — tmp_path
fixtures only; no network, no repo corpus reads for the law tests."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "svg_icon_stroke_consistency_cli.py"


def run(root, *extra):
    return subprocess.run([sys.executable, str(CLI), "--root", str(root),
                           "--json", *extra],
                          capture_output=True, text=True)


def laws(payload):
    return [f["law"] for f in payload["findings"]]


LUCIDE = ('<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
          'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
          '<path d="M3 12h18"/><path d="M12 3v18"/></svg>')


# ------------------------------------------------------------- baseline + S1
def test_reference_grid_icon_is_clean(tmp_path):
    (tmp_path / "a.html").write_text("<html><body>" + LUCIDE + "</body></html>")
    r = run(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    p = json.loads(r.stdout)
    assert laws(p) == []
    assert p["census"]["stroke_icons"] == 1


def test_s1_intra_icon_mixed_rungs_with_inheritance(tmp_path):
    """A <g stroke-width=2> child path inheriting 2, then a pasted path at 1:
    the classic paste-from-two-sets bug; inheritance must resolve through the
    tree, not per-element attribute lookup."""
    svg = ('<svg class="ico" viewBox="0 0 24 24">'
           '<g stroke-width="2"><path d="M3 12h18"/></g>'
           '<path stroke-width="1" d="M12 3v18"/></svg>')
    (tmp_path / "b.html").write_text("<body>" + svg + "</body>")
    r = run(tmp_path)
    assert r.returncode == 1, r.stdout
    p = json.loads(r.stdout)
    assert laws(p) == ["S1"]
    assert p["findings"][0]["rungs"] == [1.0, 2.0]


# --------------------------------------------------------------------- S3
def test_s3_foreign_grid_unscaled_and_rescaled_pass(tmp_path):
    """Two same-class icons: 24-grid stroke 2 (rung 2, modal) and a 48-grid
    icon still carrying literal stroke-width 2 (rung 1) — visually HALF
    weight: S3. Rescaling the 48-grid to width 4 restores rung 2 -> clean."""
    (tmp_path / "c.html").write_text(
        "<body>" + LUCIDE +
        '<svg class="ico" viewBox="0 0 48 48"><path stroke-width="2" d="M4 4h40"/></svg>'
        "</body>")
    r = run(tmp_path)
    assert r.returncode == 1
    p = json.loads(r.stdout)
    assert laws(p) == ["S3"]
    f = p["findings"][0]
    assert f["modal"] == 2.0 and f["rungs"] == [1.0]

    (tmp_path / "c.html").write_text(
        "<body>" + LUCIDE +
        '<svg class="ico" viewBox="0 0 48 48"><path stroke-width="4" d="M4 4h40"/></svg>'
        "</body>")
    r2 = run(tmp_path)
    assert r2.returncode == 0, r2.stdout
    assert laws(json.loads(r2.stdout)) == []


def test_s3_non_scaling_stroke_exempts(tmp_path):
    """vector-effect=non-scaling-stroke renders the raw width regardless of
    grid — rung is the raw width, so a 48-grid icon at 2 MATCHES modal 2."""
    (tmp_path / "d.html").write_text(
        "<body>" + LUCIDE +
        '<svg class="ico" viewBox="0 0 48 48">'
        '<path vector-effect="non-scaling-stroke" stroke-width="2" d="M4 4h40"/></svg>'
        "</body>")
    r = run(tmp_path)
    assert r.returncode == 0, r.stdout
    assert laws(json.loads(r.stdout)) == []


# ----------------------------------------------------------------- cascade
def test_css_rule_beats_presentation_attribute_inline_beats_css(tmp_path):
    """Presentation attributes sit at author specificity 0 and LOSE to any
    CSS rule; inline style= beats both. Fixture: CSS sets .ico path to 3,
    the element attr says 2, a third path overrides inline at 3 (matching),
    and a stray inline 2.5 creates the S1 mix — proving all three tiers."""
    html = ("<style>.ico path{stroke-width:3}</style><body>"
            '<svg class="ico" viewBox="0 0 24 24">'
            '<path stroke-width="2" d="M3 12h18"/>'      # css 3 wins
            '<path d="M12 3v18" style="stroke-width:2.5"/>'  # inline wins
            "</svg></body>")
    (tmp_path / "e.html").write_text(html)
    r = run(tmp_path)
    assert r.returncode == 1
    p = json.loads(r.stdout)
    assert laws(p) == ["S1"]
    assert p["findings"][0]["rungs"] == [2.5, 3.0]  # not 2.0/2.5 — attr lost


# ------------------------------------------------------------- S2 / S4 + rc
def test_s2_off_rung_advisory_and_strict(tmp_path):
    svg = ('<svg class="ico" viewBox="0 0 24 24">'
           '<path stroke-width="1.7" d="M3 12h18"/>'
           '<path stroke-width="1.7" d="M12 3v18"/></svg>')
    (tmp_path / "f.html").write_text("<body>" + svg + "</body>")
    r = run(tmp_path)
    assert r.returncode == 0, r.stdout          # advisory-only stays green
    p = json.loads(r.stdout)
    assert laws(p) == ["S2", "S2"]
    assert p["counts"]["advisories"] == 2 and p["counts"]["errors"] == 0
    rs = run(tmp_path, "--strict")
    assert rs.returncode == 1
    assert json.loads(rs.stdout)["rc"] == 1


def test_s4_linecap_on_strokeless_and_zero_width(tmp_path):
    (tmp_path / "g.html").write_text(
        "<body><svg class=\"ico\" viewBox=\"0 0 24 24\">"
        "<g stroke-linecap=\"round\"><rect x=\"1\" y=\"1\" width=\"4\" height=\"4\"/></g>"
        "<line stroke-width=\"0\" stroke-linejoin=\"miter\" x1=\"0\" y1=\"0\" x2=\"9\" y2=\"9\"/>"
        "</svg></body>")
    r = run(tmp_path)
    assert r.returncode == 0
    p = json.loads(r.stdout)
    assert laws(p) == ["S4", "S4"]


# ------------------------------------------------------------ input/boundary
def test_input_laws_rc2(tmp_path):
    empty = tmp_path / "e"
    empty.mkdir()
    r = subprocess.run([sys.executable, str(CLI)], capture_output=True, text=True)
    assert r.returncode == 2 and "at least one --root" in r.stderr
    assert run(empty).returncode == 2                      # vacuous never green
    assert run(tmp_path, "--grid", "0").returncode == 2
    assert run(tmp_path, "--top", "0").returncode == 2
    assert run(tmp_path / "nope").returncode == 2          # not a directory
    (empty / "x.html").write_text("<b>no svg</b>")
    r2 = run(empty)                    # HTML in scope, zero stroke icons: census, rc 0
    assert r2.returncode == 0 and json.loads(r2.stdout)["census"]["stroke_icons"] == 0
    nodir = tmp_path / "nohtml"; nodir.mkdir()
    assert run(nodir).returncode == 2  # zero HTML files = vacuous, never green


def test_boundary_rc3_protected_and_lan_never_echoed(tmp_path):
    protected = "/home/jonathon/" + "ZWork"
    r = run(protected)
    assert r.returncode == 3
    assert "protected tree refused" in r.stderr
    assert "ZWork" not in r.stderr.replace("protected tree refused", "")
    lan = "192.168" + ".1.5"
    r2 = run(lan)
    assert r2.returncode == 3 and "raw LAN address" in r2.stderr


def test_banned_token_in_scanned_content(tmp_path):
    (tmp_path / "bad.html").write_text("<body><p>porn</p>" + LUCIDE + "</body>")
    r = run(tmp_path)
    assert r.returncode == 3 and "banned vocabulary" in r.stderr


# ------------------------------------------------------------- determinism
def test_json_byte_deterministic(tmp_path):
    src = tmp_path / "src"; src.mkdir()
    (src / "h.html").write_text(
        "<body>" + LUCIDE +
        '<svg class="ico" viewBox="0 0 48 48"><path stroke-width="2" d="M4 4h40"/></svg>'
        "</body>")
    out_dir = tmp_path / "out"; out_dir.mkdir()
    o1, o2 = out_dir / "o1.json", out_dir / "o2.json"
    for out in (o1, o2):
        r = run(src, "--json-out", str(out))
        assert r.returncode == 1
    assert o1.read_bytes() == o2.read_bytes()


# ------------------------------------------------------------- chart scope
def test_max_vb_skips_chart_svgs_and_zero_disables(tmp_path):
    """A 640-unit diagram mixing 1 and 2 is a CHART (intentional thin grid
    lines vs heavier axis), not an icon-grid violation: default --max-vb 128
    must skip it; --max-vb 0 puts it back in scope."""
    chart = ('<svg class="chart" viewBox="0 0 640 400">'
             '<path stroke-width="1" d="M0 200h640"/>'
             '<path stroke-width="2" d="M0 380h640"/></svg>')
    (tmp_path / "i.html").write_text("<body>" + chart + "</body>")
    r = run(tmp_path)
    assert r.returncode == 0, r.stdout
    p0 = json.loads(r.stdout)
    assert p0["census"]["chart_svgs_skipped"] == 1
    assert p0["census"]["stroke_icons"] == 0
    r2 = run(tmp_path, "--max-vb", "0")
    assert r2.returncode == 1, r2.stdout
    assert json.loads(r2.stdout)["by_law"]["S1"] == 1
    assert run(tmp_path, "--max-vb", "-1").returncode == 2


def test_s4_live_when_stroke_paints_without_width(tmp_path):
    """svg initial stroke-width is 1: <svg stroke="currentColor"
    stroke-linecap="round"><path/></svg> DOES paint, so the cap hint is
    live — W350 dogfood false-positive regression."""
    (tmp_path / "a.html").write_text(
        '<body><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-linecap="round"><path d="M4 12h16"/></svg></body>')
    r = run(tmp_path)
    assert r.returncode == 0, r.stdout
    assert json.loads(r.stdout)["by_law"]["S4"] == 0
