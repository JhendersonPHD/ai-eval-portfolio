#!/usr/bin/env python3
"""W351 offline tests for svg_resource_intrinsic_size_cli.py — synthetic
tmp_path fixtures only (no repo corpus, no network). Laws R1-R5 join a
standalone .svg FILE to its REFERENCE CONTEXT (img/object/embed/CSS url)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

CLI = (Path(__file__).resolve().parents[1] / "scripts"
       / "svg_resource_intrinsic_size_cli.py")


def run(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), "--root", str(root),
                           "--json", *extra],
                          capture_output=True, text=True)


def payload_of(root: Path, *extra: str) -> dict:
    r = run(root, *extra)
    assert r.returncode in (0, 1), r.stdout + r.stderr
    return json.loads(r.stdout)


def laws(payload: dict) -> list:
    return [f["law"] for f in payload["findings"]]


def sev(payload: dict, law: str) -> list:
    return [f["severity"] for f in payload["findings"] if f["law"] == law]


def detail(payload: dict, law: str) -> str:
    ds = [f["detail"] for f in payload["findings"] if f["law"] == law]
    assert ds, law
    return ds[0]


# fixtures --------------------------------------------------------------
SVG_NOHING = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="8" height="6"/></svg>'
SVG_RATIO_ONLY = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><rect width="200" height="100"/></svg>'
SVG_SIZED_200_100 = ('<svg xmlns="http://www.w3.org/2000/svg" width="200" '
                     'height="100" viewBox="0 0 200 100"><title>ok</title>'
                     '<rect width="200" height="100"/></svg>')
SVG_SCRIPT = ('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40">'
              '<title>t</title><script>window.x=1</script></svg>')
SVG_ANCHOR = ('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40">'
              '<title>t</title><a href="https://example.invalid/"><rect '
              'width="40" height="40"/></a></svg>')
SVG_FO = ('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40">'
          '<title>t</title><foreignObject width="10" height="10"><div '
          'xmlns="http://www.w3.org/1999/xhtml">x</div></foreignObject></svg>')
SVG_EXTURL = ('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40">'
              '<title>t</title><image href="https://example.invalid/x.png" '
              'width="4" height="4"/></svg>')


def page(root: Path, name: str, body: str, svg_name: str,
         svg_text: str) -> None:
    (root / svg_name).write_text(svg_text, encoding="utf-8")
    (root / name).write_text("<html><body>" + body + "</body></html>",
                             encoding="utf-8")


# ---------------------------------------------------------------- R1
def test_r1_error_when_neither_box_nor_any_ratio(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg">', "a.svg", SVG_NOHING)
    p = payload_of(tmp_path)
    assert "R1" in laws(p)
    assert sev(p, "R1") == ["error"]
    assert "300x150" in detail(p, "R1")


def test_r1_advisory_when_ratio_only_viewbox(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg" alt="x">', "a.svg",
         SVG_RATIO_ONLY)
    p = payload_of(tmp_path)
    assert "R1" in laws(p)
    assert sev(p, "R1") == ["advisory"]
    assert "engine-divergent" in detail(p, "R1")


def test_r1_silent_when_tag_reserves_abs_box(tmp_path):
    page(tmp_path, "p.html",
         '<img src="a.svg" width="200" height="100" alt="x">', "a.svg",
         SVG_NOHING)
    assert laws(payload_of(tmp_path)) == []


def test_r1_silent_when_percentage_box_reserves_space(tmp_path):
    """width/height in % still reserve layout space — CLS risk is gone."""
    page(tmp_path, "p.html",
         '<img src="a.svg" width="100%" height="50%" alt="x">', "a.svg",
         SVG_NOHING)
    assert laws(payload_of(tmp_path)) == []


def test_r1_silent_when_file_ships_abs_size(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg" alt="x">', "a.svg",
         SVG_SIZED_200_100)
    assert laws(payload_of(tmp_path)) == []


def test_r1_height_auto_counts_as_unreserved(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg" width="200" height="auto">',
         "a.svg", SVG_NOHING)
    assert "R1" in laws(payload_of(tmp_path))


# ---------------------------------------------------------------- R2
def test_r2_letterboxed_default_meet(tmp_path):
    # box 1:1 vs file 2:1, preserveAspectRatio absent -> meet
    page(tmp_path, "p.html",
         '<img src="a.svg" width="200" height="200" alt="x">', "a.svg",
         SVG_SIZED_200_100)
    p = payload_of(tmp_path)
    assert "R2" in laws(p)
    assert "letterboxed" in detail(p, "R2")


def test_r2_stretched_when_file_says_none(tmp_path):
    (tmp_path / "a.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100" '
        'preserveAspectRatio="none"><title>t</title></svg>')
    (tmp_path / "p.html").write_text(
        '<html><body><img src="a.svg" width="200" height="200" alt="x">'
        '</body></html>')
    p = payload_of(tmp_path)
    assert "R2" in laws(p)
    assert "stretched" in detail(p, "R2")


def test_r2_silent_inside_tolerance_and_via_aspect_ratio(tmp_path):
    page(tmp_path, "ok.html",
         '<img src="a.svg" width="202" height="100" alt="x">', "a.svg",
         SVG_SIZED_200_100)          # 2.02 vs 2.0 -> 1% < tol 2%
    p = payload_of(tmp_path)
    assert "R2" not in laws(p)
    page(tmp_path, "ar.html",
         '<img src="a.svg" style="aspect-ratio: 1 / 1" alt="x">', "a.svg",
         SVG_SIZED_200_100)          # aspect-ratio IS a reservation
    p = payload_of(tmp_path)
    assert "R2" in laws(p)


def test_r2_tol_knob_widens(tmp_path):
    page(tmp_path, "p.html",
         '<img src="a.svg" width="200" height="200" alt="x">', "a.svg",
         SVG_SIZED_200_100)
    assert "R2" in laws(payload_of(tmp_path))
    assert "R2" not in laws(payload_of(tmp_path, "--tol", "0.6"))


# ---------------------------------------------------------------- R3
def test_r3_dead_promises_via_img(tmp_path):
    for name, svg, needle in (
            ("s.svg", SVG_SCRIPT, "<script>"),
            ("a.svg", SVG_ANCHOR, "<a href>"),
            ("f.svg", SVG_FO, "<foreignObject>"),
            ("e.svg", SVG_EXTURL, "external href"),
    ):
        d = tmp_path / name[0]
        d.mkdir(exist_ok=True)
        (d / "x.html").write_text(
            f'<html><body><img src="../{name}" width="40" height="40" '
            'alt="x"></body></html>')
        (tmp_path / name).write_text(svg)
        p = payload_of(tmp_path)
        hits = [f for f in p["findings"] if f["law"] == "R3"]
        assert hits, name
        assert any(needle in f["detail"] for f in hits), (name, needle)


def test_r3_css_url_context_also_gated(tmp_path):
    (tmp_path / "a.svg").write_text(SVG_SCRIPT)
    (tmp_path / "s.css").write_text(".x { background: url(a.svg); }\n")
    p = payload_of(tmp_path)
    assert any(f["law"] == "R3" and f["context"] == "css"
               for f in p["findings"])


def test_r3_object_context_exempt(tmp_path):
    """<object> is a dynamic browsing context: scripts DO run there."""
    page(tmp_path, "p.html",
         '<object data="a.svg" width="40" height="40"></object>', "a.svg",
         SVG_SCRIPT)
    assert "R3" not in laws(payload_of(tmp_path))


# ---------------------------------------------------------------- R4
def test_r4_fires_only_when_both_sides_blind(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg">', "a.svg", SVG_NOHING)
    p = payload_of(tmp_path)
    assert "R4" in laws(p)
    assert "no accessible name" in detail(p, "R4")


def test_r4_suppressions(tmp_path):
    for tag in (
        '<img src="a.svg" alt="">',                      # decorative
        '<img src="a.svg" alt="a chart">',               # named
        '<img src="a.svg" aria-label="chart">',          # aria
        '<img src="a.svg" role="presentation">',         # role
        '<a href="/x"><img src="a.svg"></a>',            # link context
    ):
        page(tmp_path, "p.html", tag, "a.svg", SVG_NOHING)
        p = payload_of(tmp_path)
        assert "R4" not in laws(p), tag


def test_r4_title_on_file_side_suppresses(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg">', "a.svg",
         SVG_NOHING.replace("</svg>", "<title>Named</title></svg>"))
    assert "R4" not in laws(payload_of(tmp_path))


# ---------------------------------------------------------------- R5
def test_r5_unsized_background_advisory(tmp_path):
    (tmp_path / "a.svg").write_text(SVG_NOHING)
    (tmp_path / "s.css").write_text(".x { background: url(a.svg); }\n")
    p = payload_of(tmp_path)
    assert "R5" in laws(p)
    assert sev(p, "R5") == ["advisory"]


def test_r5_background_size_in_block_suppresses(tmp_path):
    (tmp_path / "a.svg").write_text(SVG_NOHING)
    (tmp_path / "s.css").write_text(
        ".x { background: url(a.svg); background-size: cover; }\n")
    p = payload_of(tmp_path)
    assert "R5" not in laws(p)


# ------------------------------------------------- counted, not gated
def test_favicon_context_counted_not_gated(tmp_path):
    page(tmp_path, "p.html", '<link rel="icon" href="a.svg">', "a.svg",
         SVG_NOHING)
    p = payload_of(tmp_path)
    assert p["census"]["refs_favicon"] == 1
    assert laws(p) == []


def test_dangling_svg_refs_counted(tmp_path):
    page(tmp_path, "p.html", '<img src="gone.svg" alt="x">', "a.svg",
         SVG_SIZED_200_100)
    p = payload_of(tmp_path)
    assert p["census"]["unresolved_refs"] == 1
    assert laws(p) == []


def test_inline_svg_out_of_scope(tmp_path):
    """W339/W213 own inline <svg>; this tool must not double-report it."""
    (tmp_path / "p.html").write_text(
        "<html><body>" + SVG_NOHING + "</body></html>")
    (tmp_path / "a.svg").write_text(SVG_SIZED_200_100)   # keep scope alive
    assert laws(payload_of(tmp_path)) == []


# ---------------------------------------------------------------- rc law
def test_rc2_input_laws(tmp_path):
    assert run(tmp_path.parent / "nonexistent-dir-xyz").returncode == 2
    page(tmp_path, "p.html", '<img src="a.svg" alt="x">', "a.svg",
         SVG_SIZED_200_100)
    assert run(tmp_path, "--tol", "-1").returncode == 2
    assert run(tmp_path, "--top", "0").returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "readme.txt").write_text("no media here")
    assert run(empty).returncode == 2          # vacuous scope
    out_in = tmp_path / "inside.json"
    r = run(tmp_path, "--json-out", str(out_in))
    assert r.returncode == 2 and "inside a scanned root" in r.stderr


def test_rc3_boundary_protected_name_only(tmp_path):
    """A protected PATH embedded in scanned text is content, not a path:
    must trip rc 3, and the message may echo the prefix name only."""
    page(tmp_path, "p.html",
         '<img src="a.svg" alt="see /home/jonathon/ZWork/x">', "a.svg",
         SVG_SIZED_200_100)
    r = run(tmp_path)
    assert r.returncode == 3
    assert "/home/jonathon/ZWork" in r.stderr
    assert "see /home" not in r.stderr       # content not quoted back

    lan = "192.168." + "1.20"
    page(tmp_path, "p.html", f'<img src="a.svg" alt="{lan}">', "a.svg",
         SVG_SIZED_200_100)
    assert run(tmp_path).returncode == 3
    (tmp_path / "p.html").write_text("<html><body>" + "10.0" + ".0.5"
                                     + '<img src="a.svg" alt="x"></body></html>')
    assert run(tmp_path).returncode == 3
    (tmp_path / "p.html").write_text("<html><body>127.0." + "0.1"
                                     + '<img src="a.svg" alt="x"></body></html>')
    assert run(tmp_path).returncode == 0   # loopback: legal, not RFC1918
    (tmp_path / "p.html").write_text("<html><body>so-called " + "po" + "rn"
                                     " graph<img src=a.svg></body></html>")
    assert run(tmp_path).returncode == 3


def test_json_out_byte_identical_rerun(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg">', "a.svg", SVG_NOHING)
    out_dir = tmp_path.parent / (tmp_path.name + "_o")
    out_dir.mkdir()
    a, b = out_dir / "a.json", out_dir / "b.json"
    for out in (a, b):
        r = run(tmp_path, "--json-out", str(out))
        assert r.returncode == 1           # R1 error + R4 error
    assert a.read_bytes() == b.read_bytes()


def test_strict_flips_advisory_only_run(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg" alt="x">', "a.svg",
         SVG_RATIO_ONLY)                  # R1 advisory only
    p = payload_of(tmp_path)               # rc 0 without --strict
    assert p["counts"]["errors"] == 0 and p["counts"]["advisories"] == 1
    r = run(tmp_path, "--strict")
    assert r.returncode == 1


def test_exclude_knob(tmp_path):
    page(tmp_path, "p.html", '<img src="a.svg">', "a.svg", SVG_NOHING)
    assert laws(payload_of(tmp_path, "--exclude", "p.html")) == []
