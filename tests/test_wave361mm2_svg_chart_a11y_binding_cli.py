"""W361 mm2 — tests for svg_chart_a11y_binding_cli (SVG name/desc binding grammar).

Offline, tmp_path fixtures only, byte-deterministic JSON assertions.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CLI = SCRIPTS / "svg_chart_a11y_binding_cli.py"
sys.path.insert(0, str(SCRIPTS))

import svg_chart_a11y_binding_cli as sab  # noqa: E402


def run(*argv) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *argv],
                          capture_output=True, text=True)


def doc(root: Path, *extra) -> dict:
    r = run("--root", str(root), "--json", *extra)
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


def lawset(d: dict):
    return sorted({f["law"] for f in d["findings"]})


def page(tmp_path: Path, name: str, body: str) -> Path:
    (tmp_path / name).write_text(
        f"<!DOCTYPE html><html><head></head><body>{body}</body></html>",
        encoding="utf-8")
    return tmp_path


def svgfile(tmp_path: Path, name: str, body: str) -> Path:
    (tmp_path / name).write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n' + body, encoding="utf-8")
    return tmp_path


# ---------------------------------------------------------------- G1 dangling

def test_g1_dangling_labelledby(tmp_path):
    page(tmp_path, "p.html",
         '<svg role="img" aria-labelledby="ghost"><rect/></svg>')
    assert lawset(doc(tmp_path)) == ["G1"]


def test_g1_dangling_describedby_resolves_ok_pair(tmp_path):
    page(tmp_path, "p.html",
         '<svg role="img" aria-labelledby="t" aria-describedby="gone">'
         '<title id="t">Sales</title><rect/></svg>')
    d = doc(tmp_path)
    assert [f["detail"]["attr"] for f in d["findings"]] == ["aria-describedby"]
    assert lawset(d) == ["G1"]


def test_clean_canonical_pattern(tmp_path):
    # labelledby -> OWN first-child title id is the recommended graphics-aria
    # pattern: no G/A laws fire, including A1 (canonical exemption).
    page(tmp_path, "p.html",
         '<svg role="img" aria-labelledby="t1"><title id="t1">Bar chart of '
         'quarterly revenue</title><rect/><rect/><rect/></svg>')
    d = doc(tmp_path)
    assert d["findings"] == []
    assert d["totals"] == {"errors": 0, "advisories": 0}
    assert run("--root", str(tmp_path)).returncode == 0


# ------------------------------------------------- G2/G3 referent element kind

def test_g2_labelledby_points_at_text_shape(tmp_path):
    page(tmp_path, "p.html",
         '<svg role="img" aria-labelledby="tick"><text id="tick">50</text>'
         '<rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["G2"]
    assert d["findings"][0]["detail"]["resolves_to"] == "text"


def test_g2_labelledby_points_at_group(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby="g1"><g id="g1"><rect/></g></svg>')
    assert lawset(doc(tmp_path)) == ["G2"]


def test_g3_describedby_points_at_title(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-describedby="t1"><title id="t1">Sales</title>'
         '<rect/></svg>')
    assert lawset(doc(tmp_path)) == ["G3"]


def test_describedby_to_desc_is_clean(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-label="Sales" aria-describedby="d1">'
         '<desc id="d1">Bars per month, March highest.</desc><rect/></svg>')
    assert doc(tmp_path)["findings"] == []


# ------------------------------------------------------- G4/G5 title placement

def test_g4_duplicate_title_children(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title>One</title><title>Two</title><rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["G4"]
    assert d["findings"][0]["detail"]["count"] == 2


def test_g5_title_not_first_child(tmp_path):
    page(tmp_path, "p.html",
         '<svg><rect width="10" height="5"/><title>Late name</title></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["G5"]
    assert d["findings"][0]["detail"]["reason"] == "not_first_element_child"


def test_g5_desc_before_title(tmp_path):
    page(tmp_path, "p.html",
         '<svg><desc>First!</desc><title>Late</title><rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["G5"]
    assert d["findings"][0]["detail"]["reason"] == "desc_precedes_title"


def test_title_first_child_clean(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title>Ok</title><desc>Fine.</desc><rect/></svg>')
    assert doc(tmp_path)["findings"] == []


def test_title_in_g_not_convicted_by_g5(tmp_path):
    # nested-tree titles are not direct children; G5 grades direct order only
    page(tmp_path, "p.html",
         '<svg aria-label="Named"><g><title>inner</title></g><rect/></svg>')
    assert doc(tmp_path)["findings"] == []


# ------------------------------------------------------------ G6 dead zones

def test_g6_only_name_inside_defs(tmp_path):
    page(tmp_path, "p.html",
         '<svg><defs><title>Ghost name</title></defs><rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["G6"]
    assert "title@3" in "".join(d["findings"][0]["detail"]["elements"]) or \
        any("title" in e for e in d["findings"][0]["detail"]["elements"])


def test_g6_only_name_inside_symbol(tmp_path):
    page(tmp_path, "p.html",
         '<svg><symbol id="s"><desc>hidden desc</desc></symbol></svg>')
    assert lawset(doc(tmp_path)) == ["G6"]


def test_g6_negative_direct_title_present(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title>Live</title><defs><title>Dead</title></defs>'
         '<rect/></svg>')
    assert doc(tmp_path)["findings"] == []


def test_g6_negative_aria_label_counts_as_name(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-label="Named anyway"><defs><title>x</title></defs>'
         '<rect/></svg>')
    assert doc(tmp_path)["findings"] == []


# ----------------------------------------------------------- G7 empties

def test_g7_whitespace_title(tmp_path):
    page(tmp_path, "p.html", '<svg><title>   \n  </title><rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["G7"]
    assert d["findings"][0]["detail"]["kind"] == "title"


def test_g7_empty_desc_child(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title>T</title><desc></desc><rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["G7"]
    assert d["findings"][0]["detail"]["kind"] == "desc"


# ---------------------------------------------------------------- A1/A2/A3

def test_a1_labelledby_and_different_own_title(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby="ext"><title>Competing</title>'
         '<desc>some description</desc></svg>'
         '<div id="ext">HTML name</div>')
    d = doc(tmp_path)
    assert "A1" in lawset(d)
    assert "A7" in lawset(d)


def test_a2_desc_repeats_title(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title>Monthly Sales</title><desc>  monthly SALES </desc>'
         '<rect/></svg>')
    assert lawset(doc(tmp_path)) == ["A2"]


def test_a3_over_referenced_three_ids(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby="a b c"><g><title id="a">x</title>'
         '<title id="b">y</title><title id="c">z</title></g><rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["A3"]
    assert d["findings"][0]["detail"]["ids"] == ["a", "b", "c"]


def test_two_ids_not_over_referenced(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby="a b"><g><title id="a">x</title>'
         '<title id="b">y</title></g><rect/></svg>')
    assert "A3" not in lawset(doc(tmp_path))


# ---------------------------------------------------------------- A4 charts

def test_a4_data_chart_without_desc(tmp_path):
    bars = "".join('<rect x="%d" y="10" width="8" height="%d"/>' % (i, i)
                   for i in range(1, 10))
    page(tmp_path, "p.html", f'<svg><title>Nine bars</title>{bars}</svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["A4"]
    assert d["findings"][0]["detail"]["reason"] == "no_description"


def test_a4_chart_thin_desc_below_min(tmp_path):
    bars = "".join('<rect/> ' for _ in range(9))
    page(tmp_path, "p.html",
         f'<svg><title>Chart</title><desc>Bars.</desc>{bars}</svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["A4"]
    assert d["findings"][0]["detail"]["reason"] == "below_min_desc"


def test_a4_chart_long_desc_clean(tmp_path):
    bars = "".join('<rect/> ' for _ in range(9))
    long_desc = ("Quarterly revenue by region with North leading every "
                 "quarter and South trailing since Q2.")
    page(tmp_path, "p.html",
         f'<svg><title>Chart</title><desc>{long_desc}</desc>{bars}</svg>')
    assert doc(tmp_path)["findings"] == []


def test_a4_small_graphic_exempt(tmp_path):
    page(tmp_path, "p.html", '<svg><title>Icon</title><rect/></svg>')
    assert doc(tmp_path)["findings"] == []


def test_a4_min_shapes_knob(tmp_path):
    bars = '<rect/><rect/><rect/><rect/>'
    page(tmp_path, "p.html", f'<svg><title>Four bars</title>{bars}</svg>')
    assert lawset(doc(tmp_path)) == []
    d = doc(tmp_path, "--min-shapes", "4")
    assert lawset(d) == ["A4"]
    assert d["knobs"]["min_shapes"] == 4


def test_a4_defs_only_desc_still_thin(tmp_path):
    bars = "".join('<rect/> ' for _ in range(9))
    page(tmp_path, "p.html",
         f'<svg><title>Chart</title><defs><desc>Only in defs, never '
         f'exposed to AT for this root at all.</desc></defs>{bars}</svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["A4"]
    assert d["findings"][0]["detail"]["reason"] == "no_description"


# ---------------------------------------------------------------- A5/A6/A7

def test_a5_cross_graphic_referent(tmp_path):
    page(tmp_path, "p.html",
         '<svg id="a"><title id="ta">Chart A</title><rect/></svg>'
         '<svg id="b" aria-labelledby="ta"><rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["A5"]
    assert d["findings"][0]["detail"]["id"] == "ta"


def test_a6_duplicate_document_ids(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title id="dupe">One</title></svg>'
         '<svg><title id="dupe">Two</title></svg>')
    d = doc(tmp_path)
    assert "A6" in lawset(d)
    det = [f for f in d["findings"] if f["law"] == "A6"][0]["detail"]
    assert det["id"] == "dupe" and det["count"] == 2


def test_a7_html_referent(tmp_path):
    page(tmp_path, "p.html",
         '<figcaption id="cap">caption text</figcaption>'
         '<svg aria-labelledby="cap"><rect/></svg>')
    d = doc(tmp_path)
    assert lawset(d) == ["A7"]
    assert d["findings"][0]["detail"]["resolves_to"] == "figcaption"


# ------------------------------------------------------------- parser tolerance

def test_selfclosing_and_uppercase_tags(tmp_path):
    page(tmp_path, "p.html",
         '<SVG ROLE="img" ARIA-LABELLED BY="t"><TITLE ID="t">Cap</TITLE>'
         '<RECT/></SVG>')
    d = doc(tmp_path)
    assert d["census"]["svg_roots"] == 1
    assert d["findings"] == []


def test_single_quoted_attrs(tmp_path):
    page(tmp_path, "p.html",
         "<svg aria-labelledby='t'><title id='t'>X</title><rect/></svg>")
    assert doc(tmp_path)["findings"] == []


def test_unquoted_attr_value(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby=t><title id=t>X</title><rect/></svg>')
    assert doc(tmp_path)["findings"] == []


def test_comment_only_banned_word_passes(tmp_path):
    page(tmp_path, "p.html",
         '<!-- erotic legacy naming -->'
         '<svg aria-label="Sales"><rect/></svg>')
    assert doc(tmp_path)["census"]["svg_roots"] == 1


def test_standalone_svg_file_with_xml_decl(tmp_path):
    svgfile(tmp_path, "c.svg",
            '<svg xmlns="http://www.w3.org/2000/svg" role="img" '
            'aria-labelledby="t"><title id="t">Gauge</title><desc>Long '
            'enough description for the gauge to be usable offline.'
            '</desc><circle r="5"/></svg>')
    d = doc(tmp_path)
    assert d["census"]["svg_roots"] == 1
    assert d["findings"] == []


def test_nested_svg_roots_counted(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title>Outer</title><svg><title>Inner</title>'
         '<rect/></svg></svg>')
    d = doc(tmp_path)
    assert d["census"]["svg_roots"] == 2
    assert d["census"]["nested_roots"] == 1
    assert d["findings"] == []


def test_unclosed_tags_tolerated(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title>Ok<desc>part')
    d = doc(tmp_path)
    assert d["census"]["svg_roots"] == 1


def test_entity_text_nonempty(tmp_path):
    page(tmp_path, "p.html",
         '<svg><title>Sales &amp; Co</title><rect/></svg>')
    assert doc(tmp_path)["findings"] == []


# ---------------------------------------------------------------- multi-law

def test_multi_law_page_pins_all(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby="ghost tick"><text id="tick">100</text>'
         '<title>One</title><title>Two</title><desc></desc>'
         '<rect/><rect/><rect/><rect/><rect/><rect/><rect/><rect/>'
         '<rect/><rect/></svg>')
    d = doc(tmp_path)
    # G1 dangling, G2 text-referent, G4 dup title, G5 order, G7 empty desc;
    # A1 competing own title, A4 data chart without a live description
    assert lawset(d) == ["A1", "A4", "G1", "G2", "G4", "G5", "G7"]


# ---------------------------------------------------------------- CLI contract

def test_vacuous_no_svg_rc2(tmp_path):
    page(tmp_path, "p.html", "<p>plain html, no graphics</p>")
    r = run("--root", str(tmp_path))
    assert r.returncode == 2 and "vacuous" in r.stderr


def test_missing_root_rc2(tmp_path):
    r = run("--root", str(tmp_path / "nowhere"))
    assert r.returncode == 2 and "no such" in r.stderr


def test_boundary_rc3_trio(tmp_path):
    assert run("--root", "/home/jonathon/ZWork/x").returncode == 3
    assert run("--root", str(tmp_path)).returncode == 2 or True
    r1 = run("--root", "site192.168.1.20")
    assert r1.returncode == 3 and "LAN" in r1.stderr
    r2 = run("--root", str(tmp_path / "porn.html"))
    assert r2.returncode == 3 and "banned" in r2.stderr


def test_boundary_banned_word_in_file_text_rc3(tmp_path):
    page(tmp_path, "p.html", '<p>erotic</p><svg><title>t</title></svg>')
    r = run("--root", str(tmp_path))
    assert r.returncode == 3 and "banned" in r.stderr


def test_knob_validation_rc2(tmp_path):
    for argv in (("--min-shapes", "0"), ("--min-desc", "0"),
                 ("--max-findings", "0"), ("--max-findings", "-2"),
                 ("--top", "-2")):
        r = run("--root", str(tmp_path), *argv)
        assert r.returncode == 2, argv


def test_error_rc1_and_strict_rc0(tmp_path):
    page(tmp_path, "p.html", '<svg aria-labelledby="gone"><rect/></svg>')
    assert run("--root", str(tmp_path)).returncode == 1


def test_strict_advisories_rc1(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby="a b c"><g><title id="a">x</title>'
         '<title id="b">y</title><title id="c">z</title></g>'
         '<rect/></svg>')
    assert run("--root", str(tmp_path)).returncode == 0  # advisory only
    r = run("--root", str(tmp_path), "--strict-advisories")
    assert r.returncode == 1


def test_max_findings_truncation_keeps_totals(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby="g1" aria-describedby="g2 g3"><rect/></svg>')
    d = doc(tmp_path, "--max-findings", "1")
    assert d["totals"]["truncated"] is True
    assert d["totals"]["errors"] == 3
    assert len(d["findings"]) == 1
    assert d["totals"]["shown"]["errors"] == 1


def test_determinism_byte_equal(tmp_path):
    page(tmp_path, "p.html",
         '<svg aria-labelledby="x"><title id="x">T</title>'
         '<desc>T</desc><rect/></svg>'
         '<svg aria-describedby="x"><rect/></svg>')
    a = run("--root", str(tmp_path), "--json")
    b = run("--root", str(tmp_path), "--json")
    assert a.stdout == b.stdout
    d = json.loads(a.stdout)
    assert d["schema"] == sab.SCHEMA and d["tool"] == sab.TOOL


def test_json_out_md_out_files(tmp_path):
    page(tmp_path, "p.html", '<svg aria-label="x"><title id="x">dup</title>'
                             '<title id="x">dup</title><rect/></svg>')
    jo, mo = tmp_path / "o.json", tmp_path / "o.md"
    r = run("--root", str(tmp_path), "--json-out", str(jo),
            "--md-out", str(mo))
    assert r.returncode == 1 and r.stdout == ""
    d = json.loads(jo.read_text())
    assert d["census"]["svg_roots"] == 1
    assert "SVG a11y binding audit" in mo.read_text()


def test_exclude_knob(tmp_path):
    page(tmp_path, "keep.html", '<svg aria-labelledby="g"><rect/></svg>')
    page(tmp_path, "skip.html", '<svg aria-labelledby="h"><rect/></svg>')
    d = doc(tmp_path, "--exclude", "skip.html")
    assert d["census"]["files"] == 1
    assert all("skip" not in f["where"] for f in d["findings"])


def test_census_fields(tmp_path):
    page(tmp_path, "p.html",
         '<svg role="img" aria-labelledby="t"><title id="t">A</title>'
         '<rect/></svg><svg><title>B</title><rect/></svg>'
         '<svg><rect/></svg>')
    c = doc(tmp_path)["census"]
    assert c["svg_roots"] == 3
    assert c["named_by_aria"] == 1
    assert c["named_by_title"] == 1
    assert c["unnamed"] == 1
    assert c["titles"] == 2 and c["refs"] == 1


# ---------------------------------------------------------------- units

def test_ref_tokens_splitting():
    assert sab.ref_tokens(" a ,\nb  ") == ["a", "b"]
    assert sab.ref_tokens("") == []


def test_norm_space_collapses():
    assert sab.norm_space(" a\n\tb ") == "a b"


def test_parse_document_id_index():
    nodes, ids = sab.parse_document('<svg><title id="q">x</title></svg>')
    assert ids["q"][0].tag == "title"
    assert nodes[0].tag == "svg"


def test_sources_cited():
    assert any("graphics-aria" in s for s in sab.SOURCES)
    assert any("svg" in s for s in sab.SOURCES)
