"""W339 mm2 — offline tests for svg_viewport_box_consistency_cli.py.

Stdlib + tmp_path fixtures only: no network, no repo writes, no clock, no
pixels. The CLI is driven as a subprocess (so the rc mapping and byte
determinism are tested as shipped) and its pure helpers are imported directly.
Every HTML fixture lives in a ``site/`` subdir so the report path is never
inside a scanned root (the tool rejects that with rc 2).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "svg_viewport_box_consistency_cli.py"
EXAMPLE = ROOT / "scripts" / "svg_viewport_box_consistency_example.html"
W213 = ROOT / "scripts" / "check_svg_viewbox_aspect_cli.py"

_spec = importlib.util.spec_from_file_location("svb", CLI)
assert _spec and _spec.loader
svb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(svb)


def page(css: str, body: str) -> str:
    return ("<!DOCTYPE html><html lang=en><head><meta charset=utf-8><style>"
            + css + "</style></head><body>" + body + "</body></html>")


def site(tmp_path: Path) -> Path:
    d = tmp_path / "site"
    d.mkdir(exist_ok=True)
    return d


def run_cli(out_dir: Path, *args: str) -> tuple:
    out = out_dir / "report.json"
    res = subprocess.run([sys.executable, str(CLI), "--json-out", str(out),
                          *args], capture_output=True, text=True,
                         cwd=str(out_dir), timeout=180)
    body = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return res, body


def run_dir(tmp_path: Path, html: str, *args: str) -> tuple:
    d = site(tmp_path)
    (d / "p.html").write_text(html, encoding="utf-8")
    return run_cli(tmp_path, "--root", str(d), *args)


def laws(rep: dict, law: str) -> list:
    return [f for f in rep["findings"] if f["law"] == law]


# ------------------------------------------------------- pure helpers ----

def test_viewbox_ratio_states():
    assert svb.viewbox_ratio({"viewbox": "0 0 400 200"}) == (2.0, "ok")
    assert svb.viewbox_ratio({"viewbox": "0,0,100,50"}) == (2.0, "ok")
    assert svb.viewbox_ratio({}) == (None, "absent")
    assert svb.viewbox_ratio({"viewbox": "0 0 ${w} 100"}) == (None, "templated")
    assert svb.viewbox_ratio({"viewbox": "0 0 100"}) == (None, "malformed")
    assert svb.viewbox_ratio({"viewbox": "0 0 100 0"}) == (None, "malformed")
    assert svb.viewbox_ratio({"viewbox": "0 0 -10 10"}) == (None, "malformed")


def test_par_class_meets_by_default():
    assert svb.par_class({}) == "meet"
    assert svb.par_class({"preserveaspectratio": "none"}) == "none"
    assert svb.par_class({"preserveaspectratio": "xMinYMin slice"}) == "slice"
    assert svb.par_class({"preserveaspectratio": "defer xMaxYMax meet"}) == "meet"


def test_fixed_px_kinds():
    assert svb.fixed_px(None) == (None, "auto")
    assert svb.fixed_px("auto") == (None, "auto")
    assert svb.fixed_px("240px") == (240.0, "fixed")
    assert svb.fixed_px("100%") == (None, "fluid")
    assert svb.fixed_px("24em") == (None, "fluid")
    assert svb.fixed_px("var(--w)") == (None, "bad")
    assert svb.fixed_px("0px") == (None, "fixed0")


def test_aspect_ratio_parses_ratio_units():
    assert svb.aspect_ratio(None) == (None, "none")
    assert svb.aspect_ratio("auto") == (None, "auto")
    assert svb.aspect_ratio("4 / 3") == (4 / 3, "ratio")
    assert svb.aspect_ratio("2") == (2.0, "ratio")
    assert svb.aspect_ratio("4 / 0") == (None, "none")
    assert svb.aspect_ratio("1 / auto") == (None, "none")


def test_overflow_axes_longhand_beats_shorthand():
    assert svb.overflow_axes({"overflow": "hidden"}) == [
        ("x", "hidden"), ("y", "hidden")]
    assert svb.overflow_axes({"overflow": "auto hidden"}) == [
        ("x", "auto"), ("y", "hidden")]
    assert svb.overflow_axes({"overflow": "visible auto",
                              "overflow-x": "clip"}) == [
        ("x", "clip"), ("y", "auto")]
    assert svb.overflow_axes({}) == []


# -------------------------------------------------------------- laws ----

def test_s1_live_ratio_beats_intrinsic(tmp_path):
    res, rep = run_dir(tmp_path, page(".a{width:200px;aspect-ratio:4/3}",
                                      '<svg class="a" viewBox="0 0 100 100">'
                                      "</svg>"))
    assert res.returncode == 1
    s1 = laws(rep, "S1")
    assert len(s1) == 1 and s1[0]["severity"] == "error"
    assert "automatic size" in s1[0]["detail"]


def test_s2_inert_ratio_when_both_axes_concrete(tmp_path):
    res, rep = run_dir(tmp_path, page(
        ".a{width:200px;height:200px;aspect-ratio:16/9}",
        '<svg class="a" viewBox="0 0 100 100"></svg>'))
    assert res.returncode == 0                    # advisory only
    s2 = laws(rep, "S2")
    assert len(s2) == 1 and s2[0]["severity"] == "advisory"
    assert "no effect" in s2[0]["detail"]
    assert not laws(rep, "S1")


def test_s3_stylesheet_overrides_attribute_pair(tmp_path):
    """The core claim: the box is a CSS fact, not an attribute fact."""
    html = page("svg{width:300px;height:100px}",
                '<svg class="x" width="800" height="400" '
                'viewBox="0 0 800 400"></svg>')
    res, rep = run_dir(tmp_path, html)
    assert res.returncode == 1
    s3 = laws(rep, "S3")
    assert len(s3) == 1 and "300x100" in s3[0]["detail"]
    assert "stylesheet overrides the attribute pair" in s3[0]["detail"]
    d = site(tmp_path)
    old = subprocess.run([sys.executable, str(W213), "--root", str(d)],
                         capture_output=True, text=True, timeout=120)
    assert old.returncode == 0 and "findings=0" in old.stdout   # incumbent blind


def test_s3_names_the_crop_policy(tmp_path):
    res, rep = run_dir(tmp_path, page(
        ".a{width:100px;height:300px}.b{width:100px;height:300px}",
        '<svg class="a" viewBox="0 0 400 200"></svg>'
        '<svg class="b" viewBox="0 0 400 200" preserveAspectRatio="none">'
        "</svg>"))
    assert res.returncode == 1
    details = " ".join(f["detail"] for f in laws(rep, "S3"))
    assert "dead space" in details and "stretches" in details


def test_s4_scroll_container_and_s5_clip(tmp_path):
    res, rep = run_dir(tmp_path, page(
        ".a{width:100px;height:100px;overflow:auto hidden}"
        ".b{width:100px;height:100px;overflow-x:clip}",
        '<svg class="a" viewBox="0 0 100 100"></svg>'
        '<svg class="b" viewBox="0 0 100 100"></svg>'))
    assert res.returncode == 1
    assert len(laws(rep, "S4")) == 1 and len(laws(rep, "S5")) == 2
    assert "scrollbar or panner" in laws(rep, "S4")[0]["detail"]
    assert rep["census"]["overflow_scroll"] == 1
    assert rep["census"]["overflow_clip"] == 2


def test_a1_auto_axis_without_ratio_source(tmp_path):
    res, rep = run_dir(tmp_path, page(".a{width:120px}",
                                      '<svg class="a"></svg>'))
    assert res.returncode == 0
    a1 = laws(rep, "A1")
    assert len(a1) == 1 and "300x150" in a1[0]["detail"]


def test_clean_svg_fires_nothing(tmp_path):
    res, rep = run_dir(tmp_path, page(".a{width:200px;height:100px}",
                                      '<svg class="a" viewBox="0 0 400 200">'
                                      "</svg>"))
    assert res.returncode == 0 and rep["findings"] == []
    assert rep["errors"] == 0 and rep["advisories"] == 0


def test_fluid_axis_is_census_not_gated(tmp_path):
    res, rep = run_dir(tmp_path, page(
        ".a{width:100%;height:50px;aspect-ratio:2/1}",
        '<svg class="a" viewBox="0 0 100 100"></svg>'))
    assert res.returncode == 0 and rep["findings"] == []
    assert rep["census"]["aspect_ratio_fluid_axis"] == 1
    assert rep["census"]["css_aspect_ratio"] == 1


def test_missing_stylesheet_is_counted_not_silent(tmp_path):
    html = ('<!DOCTYPE html><html lang=en><head>'
            '<link rel="stylesheet" href="ghost.css"></head><body>'
            '<svg width="200" height="200" viewBox="0 0 10 20"></svg>'
            "</body></html>")
    res, rep = run_dir(tmp_path, html)
    assert res.returncode == 0
    assert rep["census"]["stylesheet_missing"] == 1
    assert rep["census"]["pages_with_missing_css"] == 1


def test_nested_svg_judged_as_its_own_viewport(tmp_path):
    # The outer viewport is consistent (400x200 box, 2:1 viewBox); the nested
    # one gets its own viewport and its own mismatch (50x100 box, 1:1).
    res, rep = run_dir(tmp_path, page(
        ".o{width:400px;height:200px}.i{width:50px;height:100px}",
        '<svg class="o" viewBox="0 0 400 200"><svg class="i" '
        'viewBox="0 0 100 100"></svg></svg>'))
    assert res.returncode == 1
    assert len(laws(rep, "S3")) == 1
    assert laws(rep, "S3")[0]["where"].endswith("#svg2")
    assert rep["census"]["svg_elements"] == 2


# ------------------------------------------------------------ surface ----

def test_example_fixture_law_matrix():
    res, rep = run_cli(ROOT, "--fixture", str(EXAMPLE))
    assert res.returncode == 1
    counts = {law: len(laws(rep, law)) for law in svb.LAWS}
    assert counts == {"S1": 1, "S2": 1, "S3": 3, "S4": 1, "S5": 2, "A1": 1}
    assert rep["errors"] == 5 and rep["advisories"] == 4
    assert rep["census"]["svg_elements"] == 10
    assert set(rep["census"]) == set(svb.CENSUS_KEYS)
    assert rep["schema"] == "l3-portfolio/svg-viewport-box-consistency/v1"
    assert rep["by_law"]["S1"]["name"] == "aspect_ratio_conflicts_with_viewbox"


def test_input_law_matrix(tmp_path):
    d = site(tmp_path)
    (d / "p.html").write_text(page("", ""), encoding="utf-8")
    bad_root, _ = run_cli(tmp_path, "--root", str(tmp_path / "nope"))
    assert bad_root.returncode == 2 and "input law" in bad_root.stderr
    tol_hi, _ = run_cli(tmp_path, "--root", str(d), "--tol", "0.5")
    assert tol_hi.returncode == 2 and "tol" in tol_hi.stderr
    tol_neg, _ = run_cli(tmp_path, "--root", str(d), "--tol", "-1")
    assert tol_neg.returncode == 2
    no_html, _ = run_cli(tmp_path, "--root", str(d / "empty"))
    assert no_html.returncode == 2 and "not a directory" in no_html.stderr
    (d / "empty").mkdir(exist_ok=True)
    no_html2, _ = run_cli(tmp_path, "--root", str(d / "empty"))
    assert no_html2.returncode == 2 and "no .html" in no_html2.stderr
    out_inside, _ = run_cli(tmp_path, "--root", str(d),
                            "--out", str(d / "x.txt"))
    assert out_inside.returncode == 2
    assert "inside a scanned root" in out_inside.stderr
    not_html, _ = run_cli(tmp_path, "--fixture", str(d / "ghost.html"))
    assert not_html.returncode == 2 and "not an .html file" in not_html.stderr


def test_strict_promotes_advisories(tmp_path):
    html = page(".a{width:120px}", '<svg class="a"></svg>')
    res, _ = run_dir(tmp_path, html)
    assert res.returncode == 0
    res2, _ = run_dir(tmp_path, html, "--strict")
    assert res2.returncode == 1


def test_tol_widens_and_narrows(tmp_path):
    html = page(".a{width:200px;height:100px}",
                '<svg class="a" viewBox="0 0 400 180"></svg>')   # 2.22 vs 2.0
    res, rep = run_dir(tmp_path, html)
    assert res.returncode == 1 and len(laws(rep, "S3")) == 1
    res_loose, rep_loose = run_dir(tmp_path, html, "--tol", "0.2")
    assert rep_loose["findings"] == [] and res_loose.returncode == 0


def test_deterministic_bytes_and_no_tree_writes(tmp_path):
    d = site(tmp_path)
    (d / "p.html").write_text(page(
        ".a{width:100px;height:300px}",
        '<svg class="a" viewBox="0 0 400 200"></svg>'), encoding="utf-8")
    before = sorted(p.relative_to(d) for p in d.rglob("*"))
    argv = [sys.executable, str(CLI), "--root", str(d)]
    res = subprocess.run([*argv, "--json-out", str(tmp_path / "a.json"),
                          "--out", str(tmp_path / "a.txt")],
                         capture_output=True, text=True, timeout=180)
    res2 = subprocess.run([*argv, "--json-out", str(tmp_path / "b.json"),
                           "--out", str(tmp_path / "b.txt")],
                          capture_output=True, text=True, timeout=180)
    assert res.returncode == 1 == res2.returncode
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()
    assert res.stdout == res2.stdout
    assert sorted(p.relative_to(d) for p in d.rglob("*")) == before
