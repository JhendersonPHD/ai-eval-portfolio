"""Tests for svg_aria_label_chk.py — the inline-SVG triple gate."""
import json


import svg_aria_label_chk as sa


def codes(rep):
    return [f["code"] for f in rep["findings"]]


def severities(rep):
    return {f["code"]: f["severity"] for f in rep["findings"]}


# ---------- scan / shape ----------

def test_scan_finds_nested_svgs_in_document_order():
    markup = ('<svg viewBox="0 0 8 8"><title>Outer</title>'
              '<svg viewBox="0 0 4 4"><path d="M0 0"/></svg></svg>')
    recs = sa.scan_svgs(markup)
    assert [r["index"] for r in recs] == [0, 1]
    assert recs[0]["line"] == 1
    assert 'viewBox="0 0 4 4"' in recs[0]["inner"]
    assert recs[1]["inner"] == "<path d=\"M0 0\"/>"


def test_self_closing_svg_and_quoted_single_attrs():
    rep = sa.check_svgs("<svg role='presentation' aria-hidden='true'/>")
    assert rep["svgs"] == 1 and rep["decorative"] == 1
    assert rep["findings"] == [] and rep["ok"] is True


def test_line_numbers_count_newlines():
    rep = sa.check_svgs("<div>\n\n<svg><rect/></svg>")
    assert rep["census"][0]["line"] == 3
    assert rep["findings"][0]["line"] == 3


# ---------- the clean triple ----------

def test_full_triple_passes():
    rep = sa.check_svgs('<svg role="img" viewBox="0 0 100 50">'
                        '<title>Latency curve</title></svg>')
    assert rep["ok"] is True and rep["findings"] == []
    assert rep["informative"] == 1
    c = rep["census"][0]
    assert c["role"] == "img" and c["name_source"] == "title"


def test_aria_label_can_name_a_roleless_svg_with_viewbox():
    # name OK, role missing -> exactly SA01
    rep = sa.check_svgs('<svg viewBox="0 0 10 10" aria-label="Spark">'
                        '<path d="M0 0"/></svg>')
    assert codes(rep) == [sa.SA_MISSING_ROLE]


# ---------- missing pieces ----------

def test_bare_informative_svg_flags_all_three():
    rep = sa.check_svgs("<svg><path d='M0 0h9'/></svg>")
    assert sorted(codes(rep)) == [sa.SA_MISSING_ROLE, sa.SA_MISSING_VIEWBOX,
                                  sa.SA_MISSING_NAME]
    assert all(f["severity"] == "error" for f in rep["findings"])
    assert rep["ok"] is False


def test_require_viewbox_off_relaxes_the_size_law():
    rep = sa.check_svgs('<svg role="img" aria-label="icon"></svg>',
                        require_viewbox=False)
    assert rep["findings"] == []
    rep2 = sa.check_svgs('<svg role="img" aria-label="icon"></svg>')
    assert codes(rep2) == [sa.SA_MISSING_VIEWBOX]


# ---------- viewBox law ----------

def test_bad_viewboxes_flag_sa04():
    for vb in ('viewBox="0 0 10"',            # three numbers
               'viewBox="0 0 abc 10"',        # not a number
               'viewBox="0 0 -5 10"',         # negative
               'viewBox="0 0 0 10"'):         # zero
        rep = sa.check_svgs(f'<svg role="img" aria-label="c" {vb}></svg>')
        assert sa.SA_BAD_VIEWBOX in codes(rep), vb


def test_valid_viewbox_separator_forms():
    rep = sa.check_svgs('<svg role="img" aria-label="c" '
                        'viewBox="0,0 1.5e2 .5"></svg>')
    assert codes(rep) == []


# ---------- name resolution ----------

def test_labelledby_resolves_via_page_ids():
    ids = {"lbl": "Eval radar"}
    rep = sa.check_svgs('<svg role="img" viewBox="0 0 9 9" '
                        'aria-labelledby="lbl"></svg>', page_ids=ids)
    assert rep["findings"] == []
    assert rep["census"][0]["name_source"] == "labelledby"


def test_labelledby_dangling_id_is_error():
    rep = sa.check_svgs('<svg role="img" viewBox="0 0 9 9" '
                        'aria-labelledby="gone"></svg>', page_ids={})
    f = [x for x in rep["findings"] if x["code"] == sa.SA_EMPTY_NAME][0]
    assert f["severity"] == "error" and "dangling" in f["message"]


def test_labelledby_without_id_map_is_trusted():
    rep = sa.check_svgs('<svg role="img" viewBox="0 0 9 9" '
                        'aria-labelledby="maybe"></svg>')  # page_ids=None
    assert rep["findings"] == []


def test_whitespace_label_and_empty_title_are_no_name():
    r1 = sa.check_svgs('<svg role="img" viewBox="0 0 1 1" '
                       'aria-label="   "></svg>')
    assert codes(r1) == [sa.SA_EMPTY_NAME]
    r2 = sa.check_svgs('<svg role="img" viewBox="0 0 1 1">'
                       "<title>  </title></svg>")
    assert codes(r2) == [sa.SA_EMPTY_NAME]


def test_title_with_entities_and_markup_normalizes():
    rep = sa.check_svgs("<svg role=\"img\" viewBox=\"0 0 1 1\">"
                        "<title>Accuracy &amp; <tspan>recall</tspan>"
                        "</title></svg>")
    assert rep["findings"] == []
    f_named = rep["census"][0]
    assert f_named["name_source"] == "title"


def test_nested_child_title_does_not_name_the_outer():
    # child svg's <title> belongs to the child; outer stays unnamed
    markup = ('<svg viewBox="0 0 8 8">'
              '<svg viewBox="0 0 4 4"><title>Inner</title></svg></svg>')
    rep = sa.check_svgs(markup)
    outer = [f for f in rep["findings"] if f["svg_index"] == 0]
    assert any(f["code"] == sa.SA_MISSING_NAME for f in outer)


def test_precedence_labelledby_beats_label_beats_title():
    markup = ('<svg role="img" viewBox="0 0 9 9" aria-labelledby="a" '
              'aria-label="B"><title>T</title></svg>')
    rep = sa.check_svgs(markup, page_ids={"a": "A"})
    assert rep["census"][0]["name_source"] == "labelledby"
    rep2 = sa.check_svgs(markup.replace('aria-labelledby="a" ', ""),
                         page_ids={"a": "A"})
    assert rep2["census"][0]["name_source"] == "label"
    rep3 = sa.check_svgs(markup.replace('aria-labelledby="a" ', "")
                         .replace('aria-label="B"', ""))
    assert rep3["census"][0]["name_source"] == "title"


# ---------- roles ----------

def test_invalid_role_flagged():
    rep = sa.check_svgs('<svg role="button" viewBox="0 0 9 9" '
                        'aria-label="x"></svg>')
    f = [x for x in rep["findings"] if x["code"] == sa.SA_INVALID_ROLE][0]
    assert f["severity"] == "error"


def test_graphics_document_is_valid_role():
    rep = sa.check_svgs('<svg role="graphics-document" viewBox="0 0 9 9">'
                        "<title>Doc</title></svg>")
    assert rep["ok"] is True


# ---------- decorative law ----------

def test_decorative_exempt_from_triple():
    rep = sa.check_svgs("<svg aria-hidden=\"true\">"
                        "<path d=\"M0 0\"/></svg>")
    assert rep["findings"] == [] and rep["decorative"] == 1


def test_decorative_with_name_is_conflict_warning():
    rep = sa.check_svgs('<svg aria-hidden="true" viewBox="0 0 1 1" '
                        'aria-label="oops"><path/></svg>')
    f = [x for x in rep["findings"]
         if x["code"] == sa.SA_DECOR_CONFLICT][0]
    assert f["severity"] == "warning"
    assert rep["ok"] is True  # warnings never fail the gate


def test_hidden_with_img_role_is_conflict():
    rep = sa.check_svgs('<svg aria-hidden="true" role="img" '
                        'viewBox="0 0 1 1" aria-label="x"></svg>')
    assert sa.SA_DECOR_CONFLICT in codes(rep)
    # hidden+img must NOT also demand the triple (it's decorative)
    assert sa.SA_MISSING_ROLE not in codes(rep)


# ---------- img black-box ----------

def test_img_with_anchor_child_warns_blindbox():
    rep = sa.check_svgs('<svg role="img" viewBox="0 0 9 9" '
                        'aria-label="l"><a href="/x"><text>go</text>'
                        "</a></svg>")
    f = [x for x in rep["findings"] if x["code"] == sa.SA_IMG_BLINDBOX][0]
    assert f["severity"] == "warning"
    assert rep["ok"] is True


def test_tabindex_inside_img_warns():
    rep = sa.check_svgs('<svg role="img" viewBox="0 0 9 9" '
                        'aria-label="l"><g tabindex="0"/></svg>')
    assert sa.SA_IMG_BLINDBOX in codes(rep)


def test_no_blindbox_for_graphics_document():
    rep = sa.check_svgs('<svg role="graphics-document" viewBox="0 0 9 9" '
                        'aria-label="l"><a href="/x">go</a></svg>')
    assert sa.SA_IMG_BLINDBOX not in codes(rep)


# ---------- check_html / id map ----------

def test_collect_id_texts_nested_and_selfclosing():
    html = ('<span id="a">Latency <b>budget</b></span>'
            '<p id="b">  spaced   out </p><img id="c"/>'
            '<div id="d"><span id="e">inner</span></div>')
    ids = sa.collect_id_texts(html)
    assert ids["a"] == "Latency budget"
    assert ids["b"] == "spaced out"
    assert ids["c"] == ""
    assert ids["d"] == "inner" and ids["e"] == "inner"


def test_check_html_resolves_labelledby_end_to_end():
    page = ('<!doctype html><body>'
            '<p id="cap">p99 latency by bucket</p>'
            '<svg role="img" viewBox="0 0 20 10" '
            'aria-labelledby="cap"><path d="M0 0"/></svg></body>')
    rep = sa.check_html(page)
    assert rep["ok"] is True and rep["svgs"] == 1


def test_check_html_flags_dangling_labelledby():
    page = ('<body><svg role="img" viewBox="0 0 2 2" '
            'aria-labelledby="nope"></svg></body>')
    rep = sa.check_html(page)
    assert codes(rep) == [sa.SA_EMPTY_NAME]


# ---------- report shape ----------

def test_findings_sorted_and_counts_consistent():
    rep = sa.check_svgs("<svg><path/></svg>"
                        "<svg role=\"img\" viewBox=\"0 0 -1 1\"></svg>")
    keys = [(f["svg_index"], f["code"]) for f in rep["findings"]]
    assert keys == sorted(keys)
    assert rep["counts"]["errors"] + rep["counts"]["warnings"] == \
        len(rep["findings"])
    assert rep["counts"]["svgs"] == rep["svgs"] == 2
    assert rep["schema"] == sa.SCHEMA


def test_format_findings_lines():
    rep = sa.check_svgs("<svg><path/></svg>")
    lines = sa.format_findings(rep)
    assert len(lines) == 3
    assert lines[0].startswith("svg#0 L1 SA0")


def test_report_json_serializable():
    rep = sa.check_html('<body><svg role="img"></svg></body>')
    assert json.loads(json.dumps(rep))["ok"] is False


def test_deterministic_repeat_runs():
    markup = ('<svg role="img" viewBox="0 0 1 1"><title>t</title></svg>'
              '<svg aria-hidden="true" aria-label="x"></svg>')
    assert sa.check_svgs(markup) == sa.check_svgs(markup)


def test_empty_markup_clean():
    rep = sa.check_svgs("<div>no svg here</div>")
    assert rep["svgs"] == 0 and rep["ok"] is True


def test_severity_table_frozen_membership():
    assert sa.SA_DECOR_CONFLICT not in sa.ERROR_CODES
    assert sa.SA_MISSING_ROLE in sa.ERROR_CODES
    assert set(sa.SEVERITY) == {sa.SA_MISSING_ROLE, sa.SA_MISSING_VIEWBOX,
                                sa.SA_MISSING_NAME, sa.SA_BAD_VIEWBOX,
                                sa.SA_EMPTY_NAME, sa.SA_DECOR_CONFLICT,
                                sa.SA_IMG_BLINDBOX, sa.SA_INVALID_ROLE}


def test_unknown_extra_attributes_ignored():
    rep = sa.check_svgs('<svg role="img" viewBox="0 0 9 9" '
                        'aria-label="l" data-chart="lat" '
                        'xmlns="http://www.w3.org/2000/svg"></svg>')
    assert rep["findings"] == []


def test_title_first_child_still_counts_even_not_first():
    # title law here is presence+non-empty, not position (A5 is the
    # sibling module's audit concern)
    rep = sa.check_svgs('<svg role="img" viewBox="0 0 9 9"><path/>'
                        "<title>Late</title></svg>")
    assert rep["ok"] is True


def test_check_html_skips_svg_template_strings_in_script():
    # a JS string assembling an svg is not inline SVG until it runs
    page = ("<body><div id='host'></div><script>\n"
            'var s = `<svg role="img" viewBox="0 0 ${W} ${H}"></svg>`;\n'
            "host.innerHTML = s;\n"
            "</script></body>")
    rep = sa.check_html(page)
    assert rep["svgs"] == 0 and rep["ok"] is True


def test_check_html_blanks_style_and_keeps_line_numbers():
    page = ('<body>\n<style>\nsvg { outline: 0 }\n</style>\n'
            '<svg><path/></svg></body>')
    rep = sa.check_html(page)
    assert rep["svgs"] == 1
    assert rep["census"][0]["line"] == 5
