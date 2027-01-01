"""Tests for image_lazy_attr_chk (mm2 W550) — pure unit, no file I/O."""

import json

import image_lazy_attr_chk as il


def codes(markup, **kw):
    rep = il.check_images(markup, **kw)
    return [f["code"] for f in rep["findings"]], rep


# ---- scan ----

def test_scan_counts_imgs_and_iframes_in_order():
    recs = il.scan_media('<img src="a"><iframe src="b"></iframe>'
                         '<img src="c">')
    assert [r["element"] for r in recs] == ["img", "iframe", "img"]
    assert [r["index"] for r in recs] == [0, 1, 2]


def test_scan_hero_context_via_header_and_class():
    recs = il.scan_media(
        '<header><img id="h1" src="a"></header>'
        '<div class="hero-wrap"><img id="h2" src="b"></div>'
        '<figure><img id="h3" src="c"></figure>'
        '<img id="h4" class="banner" src="d">'
        '<img id="h5" src="e">')
    hero = {r["attrs"]["id"]: r["hero"] for r in recs}
    assert hero == {"h1": True, "h2": True, "h3": False, "h4": True,
                    "h5": False}


def test_hero_token_needs_boundary_not_substring():
    # "heroine" contains "hero" but is not a hero token
    recs = il.scan_media('<div class="heroine-section"><img src="a">'
                         '</div>')
    assert recs[0]["hero"] is False


def test_scan_skips_script_bodies_directly():
    recs = il.scan_media('<script>document.write("<img src=x>")</script>')
    assert recs == []


# ---- law 1: below-fold lazy ----

def test_below_fold_img_without_loading_is_error():
    cs, rep = codes('<img src="1"><img src="2"><img src="3"><img src="4">')
    assert cs == ["IL01_below_fold_missing_lazy"]
    f = rep["findings"][0]
    assert f["severity"] == "error" and f["line"] == 1
    assert "position 4" in f["message"]


def test_first_three_imgs_need_no_lazy():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">')
    assert cs == []


def test_fold_imgs_is_configurable():
    cs, _ = codes('<img src="1"><img src="2">', fold_imgs=1)
    assert cs == ["IL01_below_fold_missing_lazy"]
    # the below-fold one is also position 2 > fold 1; hero=False
    cs0, _ = codes('<img src="1">', fold_imgs=0)
    assert cs0 == ["IL01_below_fold_missing_lazy"]


def test_eager_below_fold_also_flagged_and_named():
    cs, rep = codes('<img src="1"><img src="2"><img src="3">'
                    '<img src="4" loading="eager">')
    assert cs == ["IL01_below_fold_missing_lazy"]
    assert "loading='eager'" in rep["findings"][0]["message"]


def test_case_insensitive_and_padded_lazy_ok():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<img src="4" loading=" LAZY " width=1 height=1>')
    assert cs == []


def test_iframe_does_not_consume_fold_slots():
    # three imgs separated by iframes: 4th img is below fold
    cs, _ = codes('<img src="1"><iframe src="x"></iframe>'
                  '<img src="2"><img src="3"><img src="4">')
    assert cs == ["IL01_below_fold_missing_lazy"]


# ---- law 2: lazy on hero ----

def test_lazy_on_header_img_is_error_even_in_fold():
    cs, rep = codes('<header><img src="h" loading="lazy" width=1 '
                    'height=1></header>')
    assert cs == ["IL02_lazy_on_hero"]
    assert rep["findings"][0]["severity"] == "error"


def test_eager_or_missing_lazy_on_hero_is_clean():
    cs, _ = codes('<header><img src="h" loading="eager">'
                  '<img src="h2"></header>')
    assert cs == []


# ---- law 3: priority contradiction ----

def test_lazy_with_fetchpriority_high_is_error():
    cs, rep = codes('<img src="1"><img src="2"><img src="3">'
                    '<img src="4" loading="lazy" width=9 height=9 '
                    'fetchpriority="HIGH">')
    assert "IL03_priority_contradiction" in cs
    assert "IL01_below_fold_missing_lazy" not in cs  # lazy is set


def test_lazy_with_fetchpriority_low_is_clean():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<img src="4" loading="lazy" width=9 height=9 '
                  'fetchpriority="low">')
    assert cs == []


def test_eager_with_fetchpriority_high_is_the_right_combo():
    cs, _ = codes('<img src="h" loading="eager" fetchpriority="high">')
    assert cs == []


# ---- law 4: lazy must reserve the box ----

def test_lazy_without_dimensions_is_error():
    cs, rep = codes('<img src="1"><img src="2"><img src="3">'
                    '<img src="4" loading="lazy">')
    assert cs == ["IL04_lazy_unreserved"]
    assert "width and height" in rep["findings"][0]["message"]


def test_lazy_width_only_names_height_as_missing():
    cs, rep = codes('<img src="1"><img src="2"><img src="3">'
                    '<img src="4" loading="lazy" width=300>')
    assert cs == ["IL04_lazy_unreserved"]
    assert rep["findings"][0]["message"].count("height") >= 1
    assert "width and" not in rep["findings"][0]["message"]


def test_inline_style_dimensions_count_as_reservation():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<img src="4" loading="lazy" '
                  'style="width:320px;height:200px">')
    assert cs == []


def test_percentage_dimensions_do_not_reserve_a_box():
    cs, rep = codes('<img src="1"><img src="2"><img src="3">'
                    '<img src="4" loading="lazy" width="100%" '
                    'height="auto">')
    assert cs == ["IL04_lazy_unreserved"]
    assert "width and height" in rep["findings"][0]["message"]


def test_decimal_and_px_suffix_dimensions_ok():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<img src="4" loading="lazy" width="12.5px" '
                  'height="7">')
    assert cs == []


def test_above_fold_lazy_still_needs_box():
    # law 4 keys on lazy, not on fold position
    cs, _ = codes('<img src="1" loading="lazy">')
    assert cs == ["IL04_lazy_unreserved"]


def test_no_law4_for_non_lazy_unreserved_img():
    # missing dimensions on an eager img is NOT this gate's problem
    cs, _ = codes('<img src="1" loading="eager">')
    assert cs == []


# ---- law 5: illegal loading values ----

def test_typo_loading_is_error_and_treated_as_missing():
    cs, rep = codes('<img src="1"><img src="2"><img src="3">'
                    '<img src="4" loading="defer">')
    assert cs == ["IL01_below_fold_missing_lazy", "IL05_bad_loading_value"]
    f5 = rep["findings"][1]
    assert f5["code"] == "IL05_bad_loading_value"
    assert f5["severity"] == "error"


def test_boolean_style_loading_true_is_illegal():
    cs, _ = codes('<img loading="true">')
    assert "IL05_bad_loading_value" in cs


def test_empty_loading_value_is_legal_auto():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<img src="4" loading="" width=1 height=1>')
    assert cs == []


def test_value_legality_survives_census_only():
    cs, _ = codes('<img loading="TRUE-ISH">', census_only=True)
    assert cs == ["IL05_bad_loading_value"]
    # fold laws dropped under census_only
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<img src="4">', census_only=True)
    assert cs == []


def test_bare_loading_attribute_is_empty_auto_not_illegal():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<img src="4" loading width=1 height=1>')
    assert cs == []


# ---- law 6: lazy with no source ----

def test_lazy_empty_src_no_srcset_is_error():
    cs, rep = codes('<img loading="lazy" width=1 height=1>')
    assert cs == ["IL06_lazy_empty_src"]
    assert rep["findings"][0]["severity"] == "error"


def test_lazy_srcset_only_is_fine():
    cs, _ = codes('<img srcset="a.png 1x" loading="lazy" width=1 '
                  'height=1>')
    assert cs == []


def test_lazy_whitespace_src_is_still_empty():
    cs, _ = codes('<img src="  " loading="lazy" width=1 height=1>')
    assert cs == ["IL06_lazy_empty_src"]


# ---- iframe policy ----

def test_iframe_lazy_needs_no_dimensions():
    cs, _ = codes('<iframe src="https://x.example" loading="lazy">'
                  '</iframe>')
    assert cs == []


def test_iframe_typo_loading_flagged():
    cs, _ = codes('<iframe src="https://x.example" loading="later">'
                  '</iframe>')
    assert cs == ["IL05_bad_loading_value"]


def test_iframe_below_fold_never_gets_il01():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<iframe src="https://x.example"></iframe>')
    assert cs == []


# ---- page level ----

def test_check_html_blanks_script_templates():
    page = ('<body><div id="host"></div>\n<script>\n'
            'var t = `<img src="x.png" loading="lazy">\n`;\n'
            "host.innerHTML = t;\n</script>\n"
            '<img src="real.png"></body>')
    rep = il.check_html(page)
    assert rep["imgs"] == 1
    assert rep["census"][0]["line"] == 7


def test_check_html_line_numbers_survive_style_blanking():
    page = ('<head>\n<style>\nimg { border: 0 }\n</style>\n</head>\n'
            '<body><img src="a"></body>')
    rep = il.check_html(page)
    assert rep["census"][0]["line"] == 6


def test_format_findings_shape():
    rep = il.check_images('<img src="1"><img src="2"><img src="3">'
                          '<img src="4">')
    lines = il.format_findings(rep)
    assert len(lines) == 1
    assert lines[0].startswith("img L1 IL01_below_fold_missing_lazy "
                               "[error] 4:")


def test_report_json_roundtrip_and_counts():
    rep = il.check_html(
        '<header><img src="h" loading="lazy"></header>'
        '<img src="1"><img src="2"><img src="3"><img src="4" '
        'loading="defer">')
    assert rep == json.loads(json.dumps(rep, sort_keys=True))
    assert rep["counts"]["errors"] == rep["counts"]["imgs"] and \
        rep["counts"]["errors"] > 0
    assert rep["ok"] is False


def test_empty_page_is_ok():
    rep = il.check_html("")
    assert rep["ok"] is True and rep["imgs"] == 0 and rep["findings"] == []


def test_determinism_repeat_call():
    page = '<img src="a"><img src="b"><img src="c"><img src="d" loading="x">'
    assert il.check_images(page) == il.check_images(page)


def test_all_error_codes_are_emittable_and_census_line_fields():
    cs, rep = codes(
        '<header><img src="h" loading="lazy" width=1 height=1></header>'
        '<img src="1"><img src="2"><img src="3">'
        '<img src="4" loading="defer">'
        '<img src="5" loading="lazy">'
        '<img src="6" loading="lazy" width=1 height=1 '
        'fetchpriority="high">'
        '<img loading="lazy" width=1 height=1>')
    got = set(cs)
    assert got == {"IL01_below_fold_missing_lazy", "IL02_lazy_on_hero",
                   "IL03_priority_contradiction", "IL04_lazy_unreserved",
                   "IL05_bad_loading_value", "IL06_lazy_empty_src"}
    assert got == il.ERROR_CODES
    for f in rep["findings"]:
        assert f["line"] >= 1 and f["element"] == "img"


def test_severity_table_membership():
    # every emitted finding's severity matches ERROR_CODES membership
    rep = il.check_images(
        '<img src="1"><img src="2"><img src="3"><img src="4" '
        'loading="weird">')
    for f in rep["findings"]:
        assert (f["severity"] == "error") == (f["code"] in il.ERROR_CODES)


def test_unknown_img_attributes_are_ignored():
    cs, _ = codes('<img src="1"><img src="2"><img src="3">'
                  '<img src="4" loading="lazy" width=1 height=1 '
                  'data-analytics="x" class="card-img" alt="">')
    assert cs == []


def test_self_closing_and_uppercase_tags():
    recs = il.scan_media('<IMG SRC="a" LOADING="LAZY" WIDTH=1 HEIGHT=1/>')
    assert len(recs) == 1
    cs, _ = codes('<IMG SRC="a"><IMG SRC="b"><IMG SRC="c"><IMG SRC="d">')
    assert cs == ["IL01_below_fold_missing_lazy"]


def test_data_uri_below_fold_is_lazy_exempt():
    # bytes already in the document: nothing to defer
    cs, _ = codes('<img src="a"><img src="b"><img src="c">'
                  '<img src="data:image/png;base64,iVBOR">')
    assert cs == []
    # but an unreserved lazy data img still gets IL04
    cs, _ = codes('<img src="a"><img src="b"><img src="c">'
                  '<img src="data:image/gif,x" loading="lazy">')
    assert cs == ["IL04_lazy_unreserved"]
