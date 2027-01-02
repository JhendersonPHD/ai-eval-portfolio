"""Tests for mm2_pst_fit_q38 — poster/hero SVG headline fit checker.

Pure stdlib, offline, deterministic: every case is inline markup or a
tmp_path file; expected pixel boxes are hand-computed from the AFM
width table so a regression in measurement math fails loudly.
"""
import json
from fractions import Fraction as F

import mm2_pst_fit_q38 as m


# ------------------------------------------------------------- widths ---
def test_char_width_exact_afm_values():
    assert m.char_width_em("W") == F(944, 1000)
    assert m.char_width_em("i") == F(222, 1000)
    assert m.char_width_em(" ") == F(278, 1000)
    assert m.char_width_em("0") == F(556, 1000)
    assert m.char_width_em("G") == F(778, 1000)


def test_char_width_unknown_fallbacks():
    assert m.char_width_em("\u0416") == F(667, 1000)   # unknown upper
    assert m.char_width_em("\u0436") == F(600, 1000)   # unknown lower
    assert m.char_width_em("\u4e2d") == F(600, 1000)   # caseless CJK


def test_estimate_width_em_sums_chars():
    assert m.estimate_width_em("Wi") == F(1166, 1000)
    assert m.estimate_width_em("") == 0


# ------------------------------------------------------------ numbers ---
def test_parse_num_plain_and_px():
    assert m.parse_num("12") == 12
    assert m.parse_num(" 12.5px ") == F(25, 2)
    assert m.parse_num("-3") == -3


def test_parse_num_rejects_units_and_junk():
    # % / em / pt are invalid for x and textLength: absent, not guessed
    assert m.parse_num("50%") is None
    assert m.parse_num("2em") is None
    assert m.parse_num("10pt") is None
    assert m.parse_num("auto") is None
    assert m.parse_num(None) is None


def test_parse_list_commas_and_blanks():
    assert m.parse_list("1, 2 ,3") == [1, 2, 3]
    assert m.parse_list("  ") is None
    assert m.parse_list("1 nope") is None


def test_first_num_uses_head_of_list():
    assert m.first_num("60 120 180") == 60
    assert m.first_num(None) is None


# ------------------------------------------------------- font-size units ---
def test_font_size_units():
    assert m.resolve_font_size("40", F(10)) == 40
    assert m.resolve_font_size("40px", F(10)) == 40
    assert m.resolve_font_size("24pt", F(10)) == 32          # 24*5/4
    assert m.resolve_font_size("2em", F(50)) == 100          # parent-relative
    assert m.resolve_font_size("50%", F(80)) == 40
    assert m.resolve_font_size("1.5rem", F(999)) == 24       # root 16px


def test_font_size_keywords_and_relative():
    assert m.resolve_font_size("xx-large", F(10)) == 32
    assert m.resolve_font_size("larger", F(20)) == 24        # 20*6/5
    assert m.resolve_font_size("smaller", F(24)) == 20       # 24*5/6


def test_font_size_bad_value_inherits():
    assert m.resolve_font_size("wat", F(33)) == 33
    assert m.resolve_font_size(None, F(12)) == 12


def test_spacing_units():
    assert m.resolve_spacing("4", F(50)) == 4
    assert m.resolve_spacing("0.1em", F(50)) == 5
    assert m.resolve_spacing("normal", F(50)) == 0
    assert m.resolve_spacing(None, F(50)) == 0


# ---------------------------------------------------------- transforms ---
def test_transform_scale_uniform():
    s = m.parse_transform("scale(0.5)")
    assert s.factor == F(1, 2) and not s.crooked


def test_transform_scale_nonuniform_keeps_sx_for_width():
    s = m.parse_transform("scale(2,3)")
    assert s.factor == 2 and not s.crooked


def test_transform_matrix_axis_aligned():
    s = m.parse_transform("matrix(3,0,0,4,10,20)")
    assert s.factor == 3 and not s.crooked


def test_transform_matrix_shear_crooked():
    assert m.parse_transform("matrix(1,0.5,0,1,0,0)").crooked


def test_transform_rotate_skew_crooked():
    assert m.parse_transform("rotate(15)").crooked
    assert m.parse_transform("skewX(20)").crooked


def test_transform_translate_neutral_and_chained():
    s = m.parse_transform("translate(40,5) scale(2)")
    assert s.factor == 2 and not s.crooked
    assert m.parse_transform("").factor == 1
    assert m.parse_transform(None).factor == 1


def test_transform_negative_scale_absolute():
    assert m.parse_transform("matrix(-1,0,0,1,800,0)").factor == 1


# ------------------------------------------------------------ audit api ---
def svg(body, attrs='viewBox="0 0 1200 630"'):
    return f'<svg {attrs}>{body}</svg>'


def codes(results):
    return sorted(f.code for r in results for f in r.findings)


def one(body, attrs='viewBox="0 0 1200 630"', **kw):
    rs = m.audit_text("t.svg", svg(body, attrs), **kw)
    assert len(rs) == 1
    return rs[0]


def parse_runs(markup):
    p = m.HeadlineParser(None)
    p.feed(markup)
    p.close()
    return p.svgs[0][2]


def test_clean_hero_no_findings():
    r = one('<text x="60" y="80" font-size="40">GLASS THORN</text>')
    assert r.findings == []
    assert r.census["checked"] == 1 and r.census["overflows"] == 0


def test_pt01_start_anchor_right_overflow_exact_box():
    # x=1140 IS the band edge; 24xW x 40px = 906.24 all counts as overrun
    r = one('<text x="1140" font-size="40">' + "W" * 24 + "</text>")
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert f.severity == "error"
    assert f.detail["side"] == "right"
    assert F(f.detail["overrun_px"]) == F(90624, 100)
    assert F(f.detail["width_px"]) == F(90624, 100)


def test_pt01_left_overflow_end_anchor():
    # 4xW x 50px = 188.8; end-anchored at 20 -> left = 20-188.8 = -168.8
    # band left = 60 -> overrun 228.8
    r = one('<text x="20" font-size="50" text-anchor="end">' + "W" * 4 + "</text>")
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert f.detail["side"] == "left"
    assert F(f.detail["overrun_px"]) == F(2288, 10)


def test_middle_anchor_centers_run():
    # 2xW x 100px = 188.8 wide; middle at 600 -> 505.6..694.4 clean
    r = one('<text x="600" font-size="100" text-anchor="middle">' + "W" * 2 + "</text>")
    assert r.findings == []
    # middle at 1100 -> right 1194.4 > band 1140 -> overrun 54.4
    r2 = one('<text x="1100" font-size="100" text-anchor="middle">' + "W" * 2 + "</text>")
    f = next(x for x in r2.findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["overrun_px"]) == F(544, 10)


def test_og_card_flat_model_would_miss_wide_caps():
    # og model: 12 x 0.56em x 80px = 537.6 -> "fits"; AFM: 12xW = 906.24
    # from x=300 the real right edge 1206.24 crosses the 1140 band
    r = one('<text x="300" font-size="80">' + "W" * 12 + "</text>")
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["overrun_px"]) == F(6624, 100)


def test_pt02_textlength_squeeze():
    # 5xM natural = 4165/1000em x 100px = 416.5; textLength 300 -> 72%
    r = one('<text x="60" font-size="100" textLength="300">' + "M" * 5 + "</text>")
    f = next(x for x in r.findings if x.code == "PT02_textlength_squeeze")
    assert f.severity == "error"
    assert F(f.detail["text_length"]) == 300
    assert F(f.detail["natural"]) == F(4165, 10)


def test_pt02_not_flagged_below_heading_threshold():
    r = one('<text x="60" font-size="18" textLength="20">' + "M" * 5 + "</text>")
    assert "PT02_textlength_squeeze" not in codes([r])


def test_pt02_min_ratio_boundary():
    body = '<text x="60" font-size="100" textLength="360">' + "M" * 5 + "</text>"
    # 360/416.5 = 86.4% >= 85% floor -> clean; with floor 0.9 -> error
    assert not any(f.code == "PT02_textlength_squeeze" for f in one(body).findings)
    assert any(f.code == "PT02_textlength_squeeze"
               for f in one(body, min_ratio=F(9, 10)).findings)


def test_textlength_used_for_overflow_not_natural():
    # natural 12xW @80px = 906.24, middle at 600 -> right 1053.12+ ... wait:
    # 600+453.12 = 1053.12 clean either way; force it with middle at 700:
    # natural right = 700+453.12 = 1153.12 > 1140 (overflow), but
    # textLength 1000 (99.3% natural, above floor) -> right 1200? no:
    # 700+500 = 1200 > 1140. Use x=640: natural right 1093.12 clean; pick
    # a case where declared < natural AND both matter:
    # middle@690, textLength 880 (97%) -> right = 690+440 = 1130 clean;
    # without textLength right = 690+453.12 = 1143.12 -> would overflow.
    body = '<text x="690" font-size="80" text-anchor="middle" textLength="880">' \
           + "W" * 12 + "</text>"
    assert one(body).findings == []
    # same markup without the clamp overflows -> proves declared length wins
    over = one('<text x="690" font-size="80" text-anchor="middle">' + "W" * 12 + "</text>")
    assert any(f.code == "PT01_headline_overflow" for f in over.findings)


def test_pt03_default_font_size_warning():
    r = one('<text x="60">no size declared</text>')
    f = next(x for x in r.findings if x.code == "PT03_default_font_size")
    assert f.severity == "warning"


def test_pt03_cleared_by_ancestor_font_size():
    r = one('<g font-size="40"><text x="60">inherited size</text></g>')
    assert "PT03_default_font_size" not in codes([r])


def test_font_inheritance_svg_to_g_to_text():
    # svg 40px root -> g 80px -> text inherits 80 ("GLASS" = 2.948em*80=235.84)
    r = one('<g font-size="80"><text x="60">GLASS</text></g>',
            attrs='viewBox="0 0 1200 630" font-size="40"')
    assert r.findings == []
    assert r.census["checked"] == 1  # 80 >= 24 -> heading


def test_em_relative_to_inherited_parent():
    # parent g 50px; text 2em -> 100px; 5xW = 472 from x=640
    # right 1112 < 1140 band -> clean; a flat px read (2px) would never
    # even count as a heading, so checked==1 proves the em resolution
    r = one('<g font-size="50"><text x="640" font-size="2em">' + "W" * 5 + "</text></g>")
    assert r.findings == []
    assert r.census["checked"] == 1


def test_pt04_unknown_anchor():
    r = one('<text x="60" font-size="40" text-anchor="centerish">ANCHOR</text>')
    f = next(x for x in r.findings if x.code == "PT04_unknown_anchor")
    assert f.severity == "warning"


def test_pt05_textpath_ungradeable():
    body = ('<defs><path id="p" d="M0,0 h10"/></defs>'
            '<text font-size="40"><textPath href="#p">CURVED HEADLINE</textPath></text>')
    r = one(body)
    assert "PT05_ungradeable_geometry" in codes([r])
    assert r.census["ungradeable"] == 1
    assert r.census["checked"] == 0  # excluded from PT01/PT02


def test_pt05_rotate_text_ungradeable():
    r = one('<text font-size="80" transform="rotate(12)">SPIN</text>')
    assert "PT05_ungradeable_geometry" in codes([r])
    assert r.census["ungradeable"] == 1
    assert r.census["checked"] == 0


def test_ancestor_scale_shrinks_band_crossing():
    # 12xW@80px = 906.24 from x=640 unscaled -> right 1546 overflow
    over = one('<text x="640" font-size="80">' + "W" * 12 + "</text>")
    assert any(f.code == "PT01_headline_overflow" for f in over.findings)
    # same markup under scale(0.5): x=320, width 453.12 -> right 773 clean
    ok = one('<g transform="scale(0.5)"><text x="640" font-size="80">'
             + "W" * 12 + "</text></g>")
    assert not any(f.code == "PT01_headline_overflow" for f in ok.findings)


def test_scale_drops_below_min_size_unchecked():
    # 80px * scale(0.2) = 16 < 24 -> not a heading any more
    r = one('<g transform="scale(0.2)"><text x="500" font-size="80">'
            + "W" * 12 + "</text></g>")
    assert r.census["headings"] == 0
    assert not any(f.code == "PT01_headline_overflow" for f in r.findings)


def test_pt06_no_canvas():
    r = one('<text font-size="80">head</text>', attrs="")
    assert codes([r]) == ["PT06_no_canvas"]
    assert r.census["checked"] == 0


def test_width_attr_canvas_used_when_no_viewbox():
    r = one('<text x="90" font-size="40">' + "W" * 4 + "</text>",
            attrs='width="200" height="100"')
    # band right = 200*0.95 = 190; 4xW = 4*944/1000*40 = 151.04 from 90
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert f.detail["side"] == "right"
    assert F(f.detail["overrun_px"]) == F(5104, 100)


def test_canvas_default_override():
    body = '<svg><text x="60" font-size="40">' + "W" * 24 + "</text></svg>"
    rs = m.audit_text("d.svg", body, canvas_default=(1200, 630))
    assert "PT06_no_canvas" not in codes(rs)
    # 60 + 906.24 = 966.24 < 1140 -> fits
    assert rs[0].findings == []
    assert rs[0].census["checked"] == 1


def test_margin_insets_band():
    # 5xW x 24px = 113.28 from 1100 -> right 1213.28
    # margin 1/20 -> band 1140 -> overrun 73.28; margin 0 -> band 1200 -> 13.28
    body = '<text x="1100" font-size="24">' + "W" * 5 + "</text>"
    f = next(x for x in one(body).findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["overrun_px"]) == F(7328, 100)
    f0 = next(x for x in one(body, margin=F(0)).findings
              if x.code == "PT01_headline_overflow")
    assert F(f0.detail["overrun_px"]) == F(1328, 100)


def test_letter_spacing_px():
    # "W W": 944+278+944 = 2166/1000em x 100px = 216.6; ls 10 x 2 gaps = 20
    # from x=950 -> right 1186.6 > 1140 -> width 236.6
    r = one('<text x="950" font-size="100" letter-spacing="10">W W</text>')
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["width_px"]) == F(2366, 10)


def test_letter_spacing_em_relative_to_run_font():
    body = '<text x="950" font-size="100" letter-spacing="0.1em">W W</text>'
    r = one(body)
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["width_px"]) == F(2366, 10)  # 0.1em*100 = 10px, same


def test_bold_factor_scales_width():
    # 3xW x 100px = 283.2; bold -> x1.05 = 297.36
    r = one('<text x="1000" font-size="100" font-weight="bold">' + "W" * 3 + "</text>")
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["width_px"]) == F(29736, 100)
    # numeric >=700 is bold too; 600 is not
    r8 = one('<text x="1000" font-size="100" font-weight="800">' + "W" * 3 + "</text>")
    f8 = next(x for x in r8.findings if x.code == "PT01_headline_overflow")
    assert F(f8.detail["width_px"]) == F(29736, 100)
    r6 = one('<text x="1000" font-size="100" font-weight="600">' + "W" * 3 + "</text>")
    f6 = next(x for x in r6.findings if x.code == "PT01_headline_overflow")
    assert F(f6.detail["width_px"]) == F(2832, 10)


def test_bold_factor_override():
    body = '<text x="1000" font-size="100" font-weight="bold">' + "W" * 3 + "</text>"
    r = one(body, bold_factor=F(1))
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["width_px"]) == F(2832, 10)


def test_inline_style_font_size_and_anchor():
    r = one('<text x="600" style="font-size: 80; text-anchor: middle">'
            + "W" * 12 + "</text>")
    # 906.24 wide centred on 600 -> 146.88..1053.12 clean
    assert r.findings == []
    assert r.census["checked"] == 1
    r2 = one('<text x="700" style="text-anchor: middle; font-size: 80">'
             + "W" * 12 + "</text>")
    # right = 700 + 453.12 = 1153.12 -> overflow
    assert any(f.code == "PT01_headline_overflow" for f in r2.findings)


def test_tspan_concatenates_without_x():
    r = one('<text font-size="40">alpha <tspan>taken</tspan></text>')
    assert r.census["text_runs"] == 1
    assert r.findings == []


def test_tspan_reanchor_opits_new_run():
    # tspan with its own x starts a fresh run anchored there
    r = one('<text font-size="40">ok <tspan x="1100">' + "W" * 5 + "</tspan></text>")
    assert r.census["text_runs"] == 2
    # run 2: 1100 + 188.8 = 1288.8 -> +148.8 right; font 40 >= 24 heading
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["overrun_px"]) == F(1488, 10)
    assert F(f.detail["width_px"]) == F(1888, 10)


def test_tspan_dx_offsets_run():
    # no x -> joined single run "hi WWWWW": 2x278? hand: h=556,i=222,' '=278,
    # 5xW=4720 -> 5776/1000em x 40px = 231.04; base x = 800 + dx 300 = 1100
    # -> right 1331.04 -> +191.04
    r = one('<text x="800" font-size="40">hi <tspan dx="300">' + "W" * 5 + "</tspan></text>")
    assert r.census["text_runs"] == 1
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["overrun_px"]) == F(19104, 100)


def test_whitespace_collapse():
    bufs = parse_runs(svg('<text font-size="40">  lots\n\t  of   space  </text>'))
    assert len(bufs) == 1
    assert bufs[0].text() == "lots of space"


def test_xml_space_preserve_keeps_gaps():
    bufs = parse_runs(svg('<text xml:space="preserve" font-size="40">a  b</text>'))
    assert bufs[0].text() == "a  b"
    assert bufs[0].preserve


def test_entities_decoded_into_width():
    # &amp; -> "&" = 667/1000 em; "A&B" = 667+667+667 = 2001/1000
    bufs = parse_runs(svg('<text font-size="40">A&amp;B</text>'))
    assert bufs[0].text() == "A&B"
    assert m.estimate_width_em(bufs[0].text()) == F(2001, 1000)


def test_empty_runs_skipped():
    r = one("<text font-size='40'>   </text><text font-size='40'>x</text><!-- c -->")
    assert r.census["text_runs"] == 1  # whitespace-only collapsed away


def test_multiple_svgs_independent_canvases():
    markup = (svg('<text x="60" font-size="40">A</text>')
              + svg('<text x="25" font-size="40">' + "W" * 2 + "</text>",
                    attrs='viewBox="0 0 100 50"'))
    rs = m.audit_text("two.svg", markup)
    assert len(rs) == 2
    assert rs[0].findings == []
    # canvas 100 -> band right 95; 25 + 75.52 = 100.52 -> +5.52
    f = next(x for x in rs[1].findings if x.code == "PT01_headline_overflow")
    assert F(f.detail["overrun_px"]) == F(552, 100)


def test_unterminated_svg_flushed_at_close():
    rs = m.audit_text("u.svg", svg('<text x="1140" font-size="40">' + "W" * 24 + "</text>")
                      .replace("</svg>", ""))
    assert len(rs) == 1
    assert any(f.code == "PT01_headline_overflow" for f in rs[0].findings)


def test_multiline_body_skipped_by_min_size():
    r = one('<text x="60" font-size="16">' + "W" * 30 + "</text>")
    # huge text but 16px < 24 -> body copy, not a headline
    assert r.census["headings"] == 0
    assert not any(f.code == "PT01_headline_overflow" for f in r.findings)


def test_multi_value_x_uses_first():
    r = one('<text x="60 300" font-size="40">ok</text>')
    assert r.census["checked"] == 1
    assert r.findings == []


def test_html_wrapper_inline_svg():
    page = ('<!DOCTYPE html><html><body>'
            + svg('<text x="1100" font-size="24">' + "W" * 5 + "</text>")
            + "</body></html>")
    rs = m.audit_text("hero.html", page)
    assert any(f.code == "PT01_headline_overflow" for r in rs for f in r.findings)


def test_determinism_two_runs_identical():
    body = ('<text x="1140" font-size="40">' + "W" * 24 + "</text>"
            "<text>x</text>")
    a = m.to_json(m.audit_text("d.svg", svg(body)))
    b = m.to_json(m.audit_text("d.svg", svg(body)))
    assert a == b and a.endswith("\n")


# ---------------------------------------------------------------- json ---
def test_json_schema_shape():
    out = m.to_json(m.audit_text("s.svg", svg(
        '<text x="1140" font-size="40">' + "W" * 24 + "</text>")))
    d = json.loads(out)
    assert d["schema"] == m.SCHEMA
    assert d["tool"] == m.TOOL_NAME
    assert d["summary"]["errors"] == 1 and d["summary"]["warnings"] == 0
    f = d["findings"][0]
    assert set(f) == {"code", "severity", "location", "message", "detail"}
    assert f["detail"]["side"] == "right"
    assert d["census"]["overflows"] == 1


def test_json_strict_counts_warnings_as_errors():
    out = m.to_json(m.audit_text("s.svg", svg("<text>x</text>")), strict=True)
    d = json.loads(out)
    assert d["summary"]["strict_errors"] == (d["summary"]["errors"]
                                             + d["summary"]["warnings"])


# ----------------------------------------------------------------- cli ---
def _write(tmp_path, name, body):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return str(p)


def test_cli_rc1_on_overflow(tmp_path, capsys):
    path = _write(tmp_path, "hero.svg", svg(
        '<text x="1140" font-size="40">' + "W" * 24 + "</text>"))
    assert m.main([path]) == 1
    out = capsys.readouterr().out
    assert "PT01_headline_overflow" in out
    assert m.SCHEMA in out


def test_cli_rc0_clean(tmp_path):
    path = _write(tmp_path, "ok.svg", svg('<text x="60" font-size="40">GLASS</text>'))
    assert m.main([path]) == 0


def test_cli_rc0_warnings_without_strict(tmp_path):
    path = _write(tmp_path, "warn.svg", svg("<text>x</text>"))
    assert m.main([path]) == 0
    assert m.main([path, "--strict"]) == 1


def test_cli_rc2_bad_margin(tmp_path, capsys):
    path = _write(tmp_path, "m.svg", svg("<text>x</text>"))
    assert m.main([path, "--margin", "0.75"]) == 2
    assert "--margin" in capsys.readouterr().err


def test_cli_rc2_bad_canvas_and_ratio(tmp_path, capsys):
    path = _write(tmp_path, "c.svg", svg("<text>x</text>"))
    assert m.main([path, "--canvas", "wide"]) == 2
    assert m.main([path, "--min-ratio", "0"]) == 2
    assert m.main([path, "--min-ratio", "abc"]) == 2


def test_cli_rc2_missing_path(tmp_path, capsys):
    assert m.main([str(tmp_path / "ghost.svg")]) == 2
    assert "not found" in capsys.readouterr().err


def test_cli_directory_scan_sorted(tmp_path, capsys):
    _write(tmp_path, "b.svg", svg(
        '<text x="1140" font-size="40">' + "W" * 24 + "</text>"))
    _write(tmp_path, "a.html", "<p>no svg here</p>")
    (tmp_path / "sub").mkdir()
    _write(tmp_path, "sub/z.svg", svg("<text>x</text>", attrs=""))
    _write(tmp_path, "skip.txt", "ignore me")
    rc = m.main([str(tmp_path)])
    assert rc == 1
    out = capsys.readouterr().out
    assert "PT06_no_canvas" in out and "b.svg" in out
    assert "skip.txt" not in out


def test_cli_json_flag(tmp_path, capsys):
    path = _write(tmp_path, "j.svg", svg(
        '<text x="1140" font-size="40">' + "W" * 24 + "</text>"))
    assert m.main([path, "--json"]) == 1
    d = json.loads(capsys.readouterr().out)
    assert d["tool"] == m.TOOL_NAME and d["svgs"] == 1


def test_cli_quiet(tmp_path, capsys):
    path = _write(tmp_path, "q.svg", svg('<text font-size="40">x</text>'))
    assert m.main([path, "--quiet"]) == 0
    out = capsys.readouterr().out
    assert not out.startswith("mm2_pst_fit_q38 v")


def test_cli_canvas_override_no_viewbox(tmp_path, capsys):
    body = '<svg><text x="1100" font-size="24">' + "W" * 5 + "</text></svg>"
    path = _write(tmp_path, "cv.svg", body)
    assert m.main([path]) == 0          # PT06 warning only -> rc 0
    assert m.main([path, "--canvas", "1200x630"]) == 1
    assert "PT01_headline_overflow" in capsys.readouterr().out


def test_public_surface():
    assert callable(m.estimate_width_em) and callable(m.measure)
    assert m.SCHEMA == "l3-portfolio/mm2-pst-fit/v1"
    assert set(m.ERROR_LAWS) == {"PT01_headline_overflow",
                                 "PT02_textlength_squeeze"}
    assert len(m.ALL_LAWS) == 6


def test_fraction_exactness_no_float_drift():
    # 24xW@40px: exact rational 906.24; float drift would print 906.23999..
    r = one('<text x="1140" font-size="40">' + "W" * 24 + "</text>")
    f = next(x for x in r.findings if x.code == "PT01_headline_overflow")
    assert f.detail["width_px"] == "906.24"
