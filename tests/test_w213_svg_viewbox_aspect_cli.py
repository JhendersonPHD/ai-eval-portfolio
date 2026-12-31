"""W213 (mm2, 2026-12-26) — inline SVG viewBox-vs-box aspect contract.

Tiny tmp_path trees only (no repo copies). Pins the aspect AGREEMENT axis
nobody owns: check_html_media R5 = viewBox PRESENCE only; check_image_crop_fit
(W173) = <img> box ratio; check_inline_svg_a11y = naming. The severity split
comes from the spec: default xMidYMid meet letterboxes (F1), none distorts
(F2), slice covers intentionally (A1 advisory).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from check_svg_viewbox_aspect_cli import main  # noqa: E402


def run(tmp_path, files, *extra, sub="site"):
    site = tmp_path / sub
    site.mkdir(parents=True, exist_ok=True)
    for name, html in files.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    out = tmp_path / (sub + "-out.json")
    rc = main(["--root", str(site), "--json-out", str(out), "--quiet", *extra])
    return rc, json.loads(out.read_text(encoding="utf-8"))


def test_f1_letterbox_default_meet_and_f2_none_distortion(tmp_path):
    # viewBox 4:1 into a 2:1 box: absent par -> default xMidYMid meet pads
    # (F1); par=none stretches non-uniformly (F2). Both rc1 findings.
    rc, d = run(tmp_path, {
        "a.html": '<svg viewBox="0 0 400 100" width="400" height="200"></svg>'
                  '<svg viewBox="0 0 400 100" width="400" height="200" '
                  'preserveAspectRatio="none"></svg>'})
    assert rc == 1 and (d["totals"]["F1"], d["totals"]["F2"]) == (1, 1)
    assert "letterboxes" in d["findings"][0]["detail"]
    assert "distorts" in d["findings"][1]["detail"]
    assert d["census"]["par_none"] == 1 and d["census"]["both_abs_box"] == 2


def test_a1_slice_cover_is_advisory_never_fails(tmp_path):
    # same mismatch but xMidYMid slice = intentional cover+crop -> advisory
    rc, d = run(tmp_path, {
        "b.html": '<svg viewBox="0 0 400 100" width="200" height="100" '
                  'preserveAspectRatio="xMidYMid slice"></svg>'})
    assert rc == 0 and d["totals"]["findings"] == 0
    assert d["totals"]["A1"] == 1 and "intentional cover" in d["advisories"][0]["detail"]
    assert d["census"]["par_slice"] == 1


def test_tolerance_boundary_and_zero_collapse(tmp_path):
    # 400x100 box 410x100: ratio drift 2.5% > 1% default tol -> F1;
    # at --tol 0.05 it passes. width 0 on a valid viewBox -> F3 collapse.
    rc, d = run(tmp_path, {
        "c.html": '<svg viewBox="0 0 410 100" width="400" height="100"></svg>'},
        "--tol", "0.01", sub="c1")
    assert rc == 1 and d["totals"]["F1"] == 1
    rc2, _ = run(tmp_path, {}, "--tol", "0.05", sub="c1")   # same tree
    assert rc2 == 0
    rc3, d3 = run(tmp_path, {
        "z.html": '<svg viewBox="0 0 100 100" width="0px" height="50"></svg>'},
        sub="c3")
    assert rc3 == 1 and d3["totals"]["F3"] == 1 and "collapses" in d3["findings"][0]["detail"]


def test_style_override_advisory_judges_style_box(tmp_path):
    # attrs agree with viewBox, but style forces a mismatched 2:1 box:
    # laws must fire on the STYLE box (CSS precedence) + A2 names the dead
    # attribute pair.
    rc, d = run(tmp_path, {
        "s.html": '<svg viewBox="0 0 400 200" width="400" height="200" '
                  'style="width:400px;height:100px"></svg>'})
    assert rc == 1 and (d["totals"]["F1"], d["totals"]["A2"]) == (1, 1)
    assert d["findings"][0]["detail"].startswith("viewBox ratio")
    assert "style box" in d["advisories"][0]["detail"]
    assert d["census"]["style_box"] == 1


def test_r5_non_duplication_and_relative_boxes_never_gated(tmp_path):
    # unparseable viewBox (JS template string) and %-unit boxes belong to R5
    # /container math: counted in census, zero findings, rc 0.
    rc, d = run(tmp_path, {
        "t.html": '<svg viewBox="0 0 \' + W + \' ' + str(42) + '"></svg>'
                  '<svg viewBox="0 0 400 100" width="100%" height="50%"></svg>'
                  '<svg width="64" height="64"><rect/></svg>'})
    assert rc == 0 and d["totals"]["findings"] == 0
    assert d["census"]["inline_svgs"] == 3
    assert d["census"]["viewbox_unparseable"] == 2   # template + no-viewBox
    assert d["census"]["relative_box"] == 1
    assert d["census"]["both_abs_box"] == 0


def test_rc2_input_laws(tmp_path):
    good = tmp_path / "g"
    good.mkdir()
    (good / "p.html").write_text('<svg viewBox="0 0 10 10"></svg>',
                                 encoding="utf-8")
    assert main(["--root", str(good), "--tol", "1.0", "--quiet"]) == 2
    assert main(["--root", str(good), "--tol", "-0.1", "--quiet"]) == 2
    assert main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    empty = tmp_path / "e"
    empty.mkdir()
    (empty / "x.txt").write_text("no html", encoding="utf-8")
    assert main(["--root", str(empty), "--quiet"]) == 2
    assert main(["--root", str(good), "--json-out", str(good / "o.json"),
                 "--quiet"]) == 2
