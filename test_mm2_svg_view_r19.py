"""Tests for mm2_svg_view_r19 - standalone-SVG viewBox validator (wave 577)."""
import json
import pytest

import mm2_svg_view_r19 as m


def write(tmp_path, name, content):
    p = tmp_path / name
    p.write_bytes(content.encode() if isinstance(content, str) else content)
    return p


def svg(tmp_path, name, markup):
    return write(tmp_path, name, markup)


def laws(text, tol=0.02, mn=0.001, mx=1e7):
    a = m.Audit(tol, mn, mx)
    m.check_svg_text(text, "t.svg", a)
    return a


def law_names(text, **kw):
    return sorted(f["law"] for f in laws(text, **kw).findings)


# ---------- number parsing ----------

def test_parse_viewbox_plain():
    assert m.parse_viewbox("0 0 100 50") == ([0.0, 0.0, 100.0, 50.0], None)
    assert m.parse_viewbox("10,20,30,40") == ([10.0, 20.0, 30.0, 40.0], None)
    assert m.parse_viewbox("1.5 -2.5e1 +3 .25") == ([1.5, -25.0, 3.0, .25],
                                                    None)


def test_parse_viewbox_malformed_shapes():
    for raw in ("", "   ", "0 0 100", "0 0 100 50 5", "0 0 100px 50",
                "auto 0 10 10", "0 0 1e 5", "1 2 3 4px", "0 0 100;50;"):
        got, reason = m.parse_viewbox(raw)
        assert got is None and reason == "malformed", raw


def test_parse_viewbox_nonfinite_overflow():
    # "1e400" is a well-formed NUMBER TOKEN but float() maps it to inf
    assert m.parse_viewbox("1e400 0 100 50") == (None, "nonfinite")
    assert m.parse_viewbox("0 0 -1e400 50") == (None, "nonfinite")


def test_parse_viewbox_literal_words_are_malformed():
    # spec number grammar has no inf/nan spellings; token regex rejects them
    for raw in ("nan 0 1 1", "inf 0 1 1", "Infinity 0 1 1", "-inf 0 1 1"):
        assert m.parse_viewbox(raw) == (None, "malformed"), raw


def test_parse_viewbox_underflow_is_zero_not_malformed():
    # 1e-400 parses to 0.0; the zero-extent law then owns it
    assert m.parse_viewbox("0 0 1e-400 5") == ([0.0, 0.0, 0.0, 5.0], None)


# ---------- root/nested structure ----------

def test_root_svg_tags_excludes_nested():
    t = '<svg viewBox="0 0 10 10"><svg viewBox="0 0 5 5"></svg></svg>'
    assert len(m.root_svg_tags(t)) == 1
    assert len(m.all_svg_tags(t)) == 2


def test_root_svg_tags_self_closing_siblings():
    t = '<svg viewBox="0 0 1 1"/><svg viewBox="0 0 2 2"/>'
    assert len(m.root_svg_tags(t)) == 2

def test_root_svg_tags_after_close_reopens():
    t = '<svg></svg><p>x</p><svg></svg>'
    assert len(m.root_svg_tags(t)) == 2



def test_line_numbers_multiline():
    t = '<html>\n<body>\n<svg width="9">\n</svg>\n</body>'
    a = laws(t)
    hit = [f for f in a.findings if f["law"] == m.VR_MISSING]
    assert hit and hit[0]["line"] == 3


# ---------- VR01 missing ----------

def test_vr01_root_without_viewbox():
    a = laws('<svg xmlns="x" width="100"><rect/></svg>')
    assert law_names_from(a) == [m.VR_MISSING]
    assert any(f["law"] == m.VR_MISSING and f["severity"] == "error"
               for f in a.findings)


def law_names_from(a):
    return [f["law"] for f in a.findings]


def test_vr01_no_svg_element_at_all():
    assert law_names('<html><p>chart failed to render</p></html>') == \
        [m.VR_MISSING]


def test_two_roots_each_graded():
    a = laws('<svg width="5"/><svg width="6"/>')
    assert law_names_from(a).count(m.VR_MISSING) == 2


# ---------- VR02/03/04/05/06 extent laws ----------

def test_vr02_unit_suffix():
    assert law_names('<svg viewBox="0 0 100px 50"/>') == [m.VR_MALFORMED]


def test_vr03_inf_overflow():
    assert law_names('<svg viewBox="1e400 0 100 50"/>') == [m.VR_NONFINITE]


def test_vr04_zero_width_and_underflow():
    assert law_names('<svg viewBox="0 0 0 50"/>') == [m.VR_ZERO]
    assert law_names('<svg viewBox="0 0 1e-400 5"/>') == [m.VR_ZERO]


def test_vr05_negative_extent():
    assert law_names('<svg viewBox="0 0 -5 50"/>') == [m.VR_NEGATIVE]


def test_vr06_extreme_extent_both_ends():
    assert law_names('<svg viewBox="0 0 1e9 50"/>') == [m.VR_EXTREME]
    assert law_names('<svg viewBox="0 0 0.0000001 50"/>') == [m.VR_EXTREME]


def test_extent_band_is_configurable():
    markup = '<svg viewBox="0 0 1e9 50"/>'
    assert law_names(markup, mx=1e12) == []
    markup2 = '<svg viewBox="0 0 0.0001 50"/>'
    assert law_names(markup2, mn=1e-6) == []


def test_zero_and_negative_are_distinct_laws():
    # spec: zero disables rendering; negative invalidates the attribute.
    # a viewBox with BOTH defects must report both, not one bucket
    names = law_names('<svg viewBox="0 0 -5 0"/>')
    assert names == [m.VR_ZERO, m.VR_NEGATIVE]


# ---------- VR07 aspect band ----------

def test_vr07_declared_aspect_mismatch():
    names = law_names('<svg viewBox="0 0 100 50" width="100" height="100"/>')
    assert names == [m.VR_ASPECT]
    a = laws('<svg viewBox="0 0 100 50" width="100" height="100"/>')
    assert a.findings[0]["severity"] == "warning"


def test_vr07_matching_aspect_silent():
    assert law_names('<svg viewBox="0 0 100 50" width="200" height="100"/>') \
        == []


def test_vr07_percent_lengths_and_units():
    # width="100%" height="50%": numbers extracted, ratio 2:1 matches 100x50
    assert law_names('<svg viewBox="0 0 100 50" width="100%" height="50%">'
                     '</svg>') == []
    # garbage lengths: no claim
    assert law_names('<svg viewBox="0 0 100 50" width="auto" height="50">'
                     '</svg>') == []


# ---------- VR08 content clipping ----------

def test_vr08_rect_anchor_outside():
    names = law_names('<svg viewBox="0 0 100 100">'
                      '<rect x="200" y="10"/></svg>')
    assert names == [m.VR_CLIP]


def test_vr08_abs_path_h_and_v_escaped():
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<path d="M10 10 H300"/></svg>') == [m.VR_CLIP]
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<path d="M10 10 V-90"/></svg>') == [m.VR_CLIP]


def test_vr08_relative_path_makes_no_claim():
    # pen state unknown -> the tool never guesses
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<path d="M10 10 l500 500"/></svg>') == []


def test_vr08_line_polygon_image_anchors():
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<line x1="-30" y1="5" x2="5" y2="5"/></svg>') == \
        [m.VR_CLIP]
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<polygon points="0,0 100,100 200,5"/></svg>') == \
        [m.VR_CLIP]
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<image x="-50" y="3" width="10"/></svg>') == [m.VR_CLIP]


def test_vr08_tolerance_band_inside():
    # pad = tol * extent = 2 user units; 101.5 is inside, 110 is not
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<circle cx="101.5" cy="5"/></svg>') == []
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<circle cx="110" cy="5"/></svg>') == [m.VR_CLIP]


def test_vr08_offset_origin_box():
    names = law_names('<svg viewBox="10 10 100 100">'
                      '<rect x="5" y="5"/></svg>')
    assert names == [m.VR_CLIP]
    assert law_names('<svg viewBox="10 10 100 100">'
                     '<rect x="12" y="12"/></svg>') == []


def test_vr08_nested_svg_content_is_cut():
    t = ('<svg viewBox="0 0 100 100"><rect x="1" y="1"/>'
         '<svg viewBox="0 0 50 50"><rect x="999" y="999"/></svg>'
         '<text x="7" y="8">hi</text></svg>')
    assert law_names(t) == []


def test_vr08_not_emitted_when_box_ungradeable():
    # zero extent already kills rendering; no clipping claim on top
    assert law_names('<svg viewBox="0 0 0 0"><rect x="999" y="999"/>'
                     '</svg>') == [m.VR_ZERO]


def test_vr08_defs_template_not_blamed():
    # live matplotlib pattern: a defs path at y=175299.6 painted via
    # <use x=0 y=592> inside a clip-path group must not escape the box
    t = ('<svg viewBox="0 0 100 600">'
         '<defs><path id="p" d="M 10 175299.6 L 20 127"/></defs>'
         '<use xlink:href="#p" x="0" y="592"/>'
         '<rect x="5" y="5"/></svg>')
    assert law_names(t) == []
    assert m.drawable_points(t) == [(0.0, 592.0), (5.0, 5.0)]


def test_drawable_points_cuts_symbol_and_unclosed_defs():
    assert m.drawable_points('<svg viewBox="0 0 9 9"><symbol>'
                             '<rect x="999" y="999"/></symbol>'
                             '</svg>') == []
    assert m.drawable_points('<svg viewBox="0 0 9 9"><defs>'
                             '<circle cx="999" cy="9"/></svg>') == []


def test_vr08_clip_path_group_content_not_blamed():
    # matplotlib runs the plot through <g clip-path="url(#c)"> and lets
    # line vertices run to y=175299; author declared the cut, so no claim
    t = ('<svg viewBox="0 0 100 100">'
         '<g clip-path="url(#c)"><path d="M 10 10 L 20 175299"/></g>'
         '<rect x="5" y="5"/></svg>')
    assert law_names(t) == []
    # unguarded sibling still escapes
    assert law_names('<svg viewBox="0 0 100 100">'
                     '<path d="M 10 10 L 20 175299"/>'
                     '<rect x="5" y="5"/></svg>') == [m.VR_CLIP]


def test_drawable_points_kinds():
    t = ('<svg viewBox="0 0 100 100"><rect x="90" y="90"/>'
         '<path d="M10 10 H300 V-5 l5 5"/>'
         '<circle cx="50.5" cy="50"/></svg>')
    pts = m.drawable_points(t)
    assert (10.0, 10.0) in pts and (90.0, 90.0) in pts
    assert (50.5, 50.0) in pts
    xs = [p for p in pts if p[0] == 300.0]
    ys = [p for p in pts if p[1] == -5.0]
    assert xs and ys  # H/V anchors carry one known axis


# ---------- nested grammar grading ----------

def test_nested_zero_viewbox_graded():
    names = law_names('<svg viewBox="0 0 10 10">'
                      '<svg viewBox="0 0 5 0"/></svg>')
    assert names == [m.VR_ZERO]


def test_nested_without_any_declared_len_skipped():
    a = laws('<svg viewBox="0 0 10 10"><svg x="1"/></svg>')
    assert a.findings == []
    assert a.nested_checked == 0


def test_counters_after_mixed_run():
    a = laws('<svg viewBox="0 0 10 10"><rect x="1" y="1"/>'
             '<svg viewBox="0 0 5 5"><circle cx="1" cy="1"/></svg></svg>')
    assert a.files == 1
    assert a.roots_with_viewbox == 1
    assert a.nested_checked == 1
    assert a.points_checked == 1  # nested circle is cut


# ---------- file/dir walking ----------

def test_audit_paths_walks_dir_sorted(tmp_path):
    svg(tmp_path, "b.svg", '<svg viewBox="0 0 1 1"/>')
    svg(tmp_path, "a.svg", '<svg width="1"/>')
    write(tmp_path, "c.txt", "not svg")
    sub = tmp_path / "sub"
    sub.mkdir()
    svg(sub, "d.svg", '<svg viewBox="0 0 2 2"/>')
    a, refusal = m.audit_paths([str(tmp_path)], 0.02, 0.001, 1e7)
    assert refusal is None
    assert a.files == 3
    assert [f["file"] for f in a.findings] == ["a.svg"]


def test_audit_paths_banned_root(tmp_path):
    a, refusal = m.audit_paths(["/"], 0.02, 0.001, 1e7)
    assert refusal and "banned root" in refusal


def test_audit_paths_missing(tmp_path):
    _, refusal = m.audit_paths([str(tmp_path / "nope")], 0.02, 0.001, 1e7)
    assert refusal and "does not exist" in refusal


def test_files_and_paths_modes(tmp_path):
    p = svg(tmp_path, "ok.svg", '<svg viewBox="0 0 1 1"/>')
    a, refusal = m.audit_paths([str(p)], 0.02, 0.001, 1e7)
    assert refusal is None and a.files == 1


# ---------- report surfaces ----------

def test_summary_keys():
    a = laws('<svg viewBox="0 0 10 10"/>')
    s = m.summary(a, "paths")
    for k in ("schema", "tool", "mode", "tol", "min_extent", "max_extent",
              "files", "roots_with_viewbox", "nested_checked",
              "points_checked", "by_law", "errors", "warnings", "clean"):
        assert k in s, k
    assert s["schema"] == "l3-portfolio/mm2-svg-view-r19/v1"
    assert s["clean"] is True and s["errors"] == 0


def test_error_and_warning_tallies():
    a = laws('<svg viewBox="0 0 100 50" width="100" height="100">'
             '<rect x="999" y="999"/></svg>')
    s = m.summary(a, "paths")
    assert s["errors"] == 0 and s["warnings"] == 2
    assert s["by_law"] == {m.VR_ASPECT: 1, m.VR_CLIP: 1}


def test_to_json_roundtrip():
    a = laws('<svg width="9"/>')
    doc = json.loads(m.to_json(a, "root"))
    assert doc["errors"] == 1
    assert doc["findings"][0]["law"] == m.VR_MISSING
    assert isinstance(doc["findings"][0]["line"], int)
    assert doc["findings"][0]["severity"] == "error"


def test_render_md_clean_and_dirty():
    a = laws('<svg viewBox="0 0 1 1"/>')
    assert "none" in m.render_md(a, "paths")
    b = laws('<svg width="9"/>')
    text = m.render_md(b, "paths")
    assert m.VR_MISSING in text and "| file |" in text


# ---------- CLI ----------

def run_cli(tmp_path, argv):
    return m.main(argv)


def test_cli_clean_rc0(tmp_path):
    svg(tmp_path, "ok.svg", '<svg viewBox="0 0 9 9"><rect x="1" y="1"/></svg>')
    assert run_cli(tmp_path, [str(tmp_path)]) == 0


def test_cli_error_rc1(tmp_path):
    svg(tmp_path, "bad.svg", '<svg width="9"/>')
    assert run_cli(tmp_path, [str(tmp_path)]) == 1


def test_cli_warning_rc0_and_strict_rc1(tmp_path):
    svg(tmp_path, "w.svg", '<svg viewBox="0 0 100 100">'
                           '<rect x="999" y="999"/></svg>')
    assert run_cli(tmp_path, [str(tmp_path)]) == 0
    assert run_cli(tmp_path, [str(tmp_path), "--strict"]) == 1


def test_cli_json_flat(tmp_path, capsys):
    svg(tmp_path, "bad.svg", '<svg/>')
    assert run_cli(tmp_path, [str(tmp_path), "--json"]) == 1
    doc = json.loads(capsys.readouterr().out)
    assert doc["errors"] == 1 and doc["files"] == 1
    assert doc["by_law"][m.VR_MISSING] == 1


def test_cli_quiet_silent(tmp_path, capsys):
    svg(tmp_path, "bad.svg", '<svg/>')
    assert run_cli(tmp_path, [str(tmp_path), "--quiet"]) == 1
    assert capsys.readouterr().out == ""


def test_cli_rc2_bad_flags(tmp_path):
    assert run_cli(tmp_path, [str(tmp_path), "--tol", "0"]) == 2
    assert run_cli(tmp_path, [str(tmp_path), "--tol", "1"]) == 2
    assert run_cli(tmp_path,
                   [str(tmp_path), "--min-extent", "5",
                    "--max-extent", "5"]) == 2
    with pytest.raises(SystemExit) as e:
        run_cli(tmp_path, [str(tmp_path), "--tol", "x"])
    assert e.value.code == 2


def test_cli_rc2_paths(tmp_path):
    assert run_cli(tmp_path, [str(tmp_path / "missing")]) == 2
    assert run_cli(tmp_path, ["/"]) == 2
    assert run_cli(tmp_path, ["/etc"]) == 2


def test_cli_file_mode(tmp_path, capsys):
    p = svg(tmp_path, "ok.svg", '<svg viewBox="0 0 2 2"/>')
    assert run_cli(tmp_path, [str(p), "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["mode"] == "paths"
