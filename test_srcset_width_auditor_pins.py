"""Wave 63 — srcset width-descriptor auditor pins (HTML -> MD).

The CLI checks <img> tags for strictly-ascending width descriptors, the
sizes attribute when any w descriptor is present, declared intrinsic
aspect ratios, and w/x descriptors on every candidate string; it renders
violation rows plus a per-file summary in Markdown. These pins fence all
four check laws, the multi-violation law, the line law, the identity law,
the MD + summary laws, rc law, determinism, the example census, the
srcset parse law and the md-escape law.

Offline and deterministic: stdlib only, no network, no browser.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

_REPO = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "srcset_width_auditor_pins_mod",
    _REPO / "tools" / "srcset_width_auditor.py")
assert _SPEC is not None and _SPEC.loader is not None
MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MOD)

EXAMPLE = _REPO / "tools" / "srcset_example.html"

# (line, img, kind) the committed fixture must produce, sorted.
CENSUS = [
    (6, "desc.png", "non_ascending_widths"),
    (9, "nosizes.png", "missing_sizes"),
    (12, "noaspect.png", "missing_aspect"),
    (15, "dup.png", "non_ascending_widths"),
    (21, "bare.png", "missing_descriptor"),
    (24, "multi.png", "missing_aspect"),
    (24, "multi.png", "missing_sizes"),
    (24, "multi.png", "non_ascending_widths"),
    (27, "p|ipe.png", "missing_sizes"),
]


def _rows(html: str, name: str = "x.html"):
    rows, _n = MOD.audit_html(name, html)
    return rows


def _keys(rows: list[dict]) -> list[tuple[int, str, str]]:
    return [(r["line"], r["img"], r["kind"]) for r in rows]


# ---------------------------------------------------------------- P1 ascending

def test_p1_ascending_widths_law():
    rows = _rows('<img src="a.png" width="10" height="10" '
                 'srcset="a-800.png 800w, a-400.png 400w" sizes="100vw">')
    assert [r["kind"] for r in rows] == ["non_ascending_widths"]
    assert rows[0]["detail"].startswith("widths [800, 400]")
    rows = _rows('<img src="a.png" width="10" height="10" '
                 'srcset="a-400.png 400w, a-800.png 800w" sizes="100vw">')
    assert rows == []


# ---------------------------------------------------------------- P2 sizes

def test_p2_sizes_law():
    rows = _rows('<img src="a.png" width="10" height="10" '
                 'srcset="a-400.png 400w">')
    assert [r["kind"] for r in rows] == ["missing_sizes"]
    rows = _rows('<img src="a.png" width="10" height="10" '
                 'srcset="a-400.png 400w" sizes="100vw">')
    assert rows == []


# ---------------------------------------------------------------- P3 x-only

def test_p3_sizes_na_for_x_only_law():
    rows = _rows('<img src="a.png" width="10" height="10" '
                 'srcset="a-1x.png 1x, a-2x.png 2x">')
    assert rows == []          # sizes NOT required for x-only srcset


# ---------------------------------------------------------------- P4 aspect

def test_p4_aspect_law():
    rows = _rows('<img src="a.png" srcset="a-400.png 400w" sizes="100vw">')
    assert [r["kind"] for r in rows] == ["missing_aspect"]
    rows = _rows('<img src="a.png" width="0" height="10" '
                 'srcset="a-400.png 400w" sizes="100vw">')
    assert [r["kind"] for r in rows] == ["missing_aspect"]
    rows = _rows('<img src="a.png" width="10" height="10" '
                 'srcset="a-400.png 400w" sizes="100vw">')
    assert rows == []


# ---------------------------------------------------------------- P5 descriptor

def test_p5_descriptor_law():
    rows = _rows('<img src="a.png" width="10" height="10" '
                 'srcset="a.png, a-2x.png 2x" sizes="100vw">')
    assert [r["kind"] for r in rows] == ["missing_descriptor"]
    assert "a.png" in rows[0]["detail"]


# ---------------------------------------------------------------- P6 multi

def test_p6_multi_violation_law():
    rows = _rows('<img src="m.png" srcset="m-800.png 800w, m-400.png 400w">')
    assert [r["kind"] for r in rows] == ["missing_aspect", "missing_sizes",
                                         "non_ascending_widths"]


# ---------------------------------------------------------------- P7 line

def test_p7_line_law():
    rows = _rows('\n\n<img src="a.png" width="10" height="10" '
                 'srcset="a-800.png 800w, a-400.png 400w" sizes="100vw">')
    assert rows[0]["line"] == 3          # getpos of the img tag


# ---------------------------------------------------------------- P8 identity

def test_p8_identity_law():
    rows = _rows('<img src="hero.png" width="10" height="10" '
                 'srcset="hero-800.png 800w, hero-400.png 400w" sizes="100vw">')
    assert rows[0]["img"] == "hero.png"


# ---------------------------------------------------------------- P9 md
def test_p9_md_law():
    rows, n = MOD.audit_html(EXAMPLE.name, EXAMPLE.read_text())
    md = MOD.render_md(rows, [(EXAMPLE.name, n, len(rows))])
    assert md.startswith("# Srcset width-descriptor auditor\n")
    assert "| file | line | img | kind | detail |" in md
    assert "|---|---|---|---|---|" in md
    assert md.count("\n| ") == len(CENSUS) + 3     # table hdr + rows + summary hdr + summary row
    assert "## Summary" in md


# ---------------------------------------------------------------- P10 rc

def test_p10_rc_law(tmp_path):
    ex = tmp_path / "ex.html"
    ex.write_text(EXAMPLE.read_text())
    assert MOD.main(["--html", str(ex)]) == 2
    clean = tmp_path / "clean.html"
    clean.write_text('<img src="a.png" width="10" height="10" '
                     'srcset="a-400.png 400w" sizes="100vw">')
    assert MOD.main(["--html", str(clean)]) == 0
    assert MOD.main(["--html", str(tmp_path / "missing.html")]) == 1


# ---------------------------------------------------------------- P11 determ

def test_p11_determinism_law(tmp_path):
    ex = tmp_path / "ex.html"
    ex.write_text(EXAMPLE.read_text())
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    MOD.main(["--html", str(ex), "--out", str(a)])
    MOD.main(["--html", str(ex), "--out", str(b)])
    assert a.read_bytes() == b.read_bytes()


# ---------------------------------------------------------------- P12 census
def test_p12_example_census_law():
    rows, n = MOD.audit_html(EXAMPLE.name, EXAMPLE.read_text())
    assert _keys(rows) == CENSUS
    assert n == 9


# ---------------------------------------------------------------- P13 parse

def test_p13_parse_srcset_law():
    assert MOD.parse_srcset("a.png 640w, b.png 320w") == \
        [("a.png", "640w"), ("b.png", "320w")]
    assert MOD.parse_srcset("c.png 1x, d.png 2x") == \
        [("c.png", "1x"), ("d.png", "2x")]
    assert MOD.parse_srcset("e.png") == [("e.png", None)]
    assert MOD.parse_srcset("") == []
    assert MOD.descriptor_width("640w") == 640
    assert MOD.descriptor_width("2x") is None
    assert MOD.descriptor_width(None) is None


# ---------------------------------------------------------------- P14 summary

def test_p14_summary_law():
    rows, n = MOD.audit_html(EXAMPLE.name, EXAMPLE.read_text())
    md = MOD.render_md(rows, [(EXAMPLE.name, n, len(rows))])
    tail = md.split("## Summary", 1)[1]
    assert f"| {EXAMPLE.name} | 9 | 9 |" in tail


# ---------------------------------------------------------------- P15 escape

def test_p15_md_escape_law():
    rows = _rows('<img src="p|ipe.png" width="10" height="10" '
                 'srcset="p|ipe-100.png 100w">')
    md = MOD.render_md(rows, [("x.html", 1, len(rows))])
    assert "p\\|ipe.png" in md            # pipe escaped, cell stays 5-column
    row = [l for l in md.splitlines() if l.startswith("| x.html |")][0]
    assert row.count("|") == 7            # 6 structural pipes + 1 escaped pipe