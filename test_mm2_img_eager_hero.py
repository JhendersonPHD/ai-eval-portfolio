#!/usr/bin/env python3
"""Tests for mm2_img_eager_hero (mm2 W559) — hero eagerness / fp budget.

Pure stdlib (html.parser + the W556 scanner), offline, deterministic.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout, redirect_stderr

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mm2_img_eager_hero as m  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE_PATH = os.path.join(HERE, "mm2_img_eager_hero.py")
SCRIPT = MODULE_PATH

# --------------------------------------------------------------------------
# helpers


def codes(report):
    return [f["code"] for f in report["findings"]]


def rep(markup, **kw):
    return m.check_html(markup, **kw)


def fold_high(n_below=1, fold=3, head=None):
    """`fold` in-fold imgs then n_below more, last one fetchpriority=high."""
    imgs = "".join(f'<img src="i{i}.png">' for i in range(fold))
    imgs += "".join(f'<img src="b{i}.png">' for i in range(n_below))
    parts = imgs.split(">")
    parts[fold] = parts[fold] + ' fetchpriority="high">'
    return (head or "") + ">".join(parts)


# ==========================================================================
# section 1: module surface


def test_module_exists():
    assert os.path.isfile(MODULE_PATH)


def test_executable_bit_set():
    assert os.access(MODULE_PATH, os.X_OK)


def test_shebang_is_python3():
    first = open(MODULE_PATH, encoding="utf-8").readline()
    assert first.startswith("#!") and "python3" in first


def test_has_main_guard():
    src = open(MODULE_PATH, encoding="utf-8").read()
    assert 'if __name__ == "__main__":' in src


def test_all_exports_public_api():
    assert m.__all__ == ["SCHEMA", "FETCH_PRIORITY_KEYWORDS",
                         "EAGER_WALL_COUNT", "ERROR_CODES",
                         "HeroEagerError", "hero_findings", "check_html",
                         "format_report", "check_files", "main"]


def test_all_names_exist():
    for name in m.__all__:
        assert hasattr(m, name), name


def test_schema_string():
    assert m.SCHEMA == "l3-portfolio/mm2-img-eager-hero/v1"


def test_fetch_priority_keywords_are_the_spec_set():
    assert set(m.FETCH_PRIORITY_KEYWORDS) == {"high", "low", "auto", ""}


def test_eager_wall_count_is_three():
    assert m.EAGER_WALL_COUNT == 3


def test_error_codes_exact():
    assert set(m.ERROR_CODES) == {"EH01_fetchpriority_invalid",
                                  "EH04_data_uri_hero"}


def test_reuses_w556_fold_default():
    from mm2_lazy_img_policy import DEFAULT_FOLD_IMGS
    assert m.DEFAULT_FOLD_IMGS == DEFAULT_FOLD_IMGS == 3


# ==========================================================================
# section 2: exception type


def test_error_subclasses_lazy_policy_error():
    assert issubclass(m.HeroEagerError, m.LazyPolicyError)


def test_error_subclasses_value_error():
    assert issubclass(m.HeroEagerError, ValueError)


@pytest.mark.parametrize("bad", [True, False, 0, -1, 1.5, "3", None, [3]])
def test_findings_rejects_bad_fold_imgs(bad):
    with pytest.raises(m.HeroEagerError):
        m.hero_findings([], fold_imgs=bad)


def test_check_html_propagates_fold_imgs_error():
    with pytest.raises(m.HeroEagerError):
        m.check_html("<img>", fold_imgs=0)


def test_check_files_propagates_fold_imgs_error(tmp_path):
    p = tmp_path / "a.html"
    p.write_text("<img>")
    with pytest.raises(m.HeroEagerError):
        m.check_files([str(p)], fold_imgs=-2)


def test_fold_imgs_one_accepted():
    assert m.check_html("<img>", fold_imgs=1)["fold_imgs"] == 1


# ==========================================================================
# section 3: EH01 fetchpriority_invalid


def test_eh01_absent_attr_ok():
    assert codes(rep('<img src="a.png">')) == []


@pytest.mark.parametrize("val", ["high", "low", "auto", ""])
def test_eh01_valid_keywords_ok(val):
    assert codes(rep(f'<img src="a.png" fetchpriority="{val}">')) == []


@pytest.mark.parametrize("val", ["highest", "1", "maximum", "Lazy",
                                 "hgh", "HIGH!", "none"])
def test_eh01_invalid_values_fire(val):
    r = rep(f'<img src="a.png" fetchpriority="{val}">')
    assert "EH01_fetchpriority_invalid" in codes(r)


def test_eh01_severity_is_error():
    f = rep('<img src="a.png" fetchpriority="highest">')["findings"][0]
    assert f["severity"] == "error" and f["code"] == "EH01_fetchpriority_invalid"


def test_eh01_case_insensitive_upper_ok():
    assert codes(rep('<img src="a.png" fetchpriority="HIGH">')) == []


def test_eh01_whitespace_padded_valid_ok():
    assert codes(rep('<img src="a.png" fetchpriority=" high ">')) == []


def test_eh01_message_names_the_declared_value():
    f = rep('<img src="a.png" fetchpriority="highest">')["findings"][0]
    assert "highest" in f["message"]


def test_eh01_breaks_ok():
    assert rep('<img src="a.png" fetchpriority="top">')["ok"] is False


def test_eh01_line_and_element_attached():
    r = rep('<p>\n<img src="a.png" fetchpriority="2">\n</p>')
    f = r["findings"][0]
    assert f["line"] == 2 and f["element"] == "img"


def test_eh01_does_not_suppress_eh02_when_value_high_ignored():
    # an invalid value is not "high": no EH02, only EH01
    r = rep(fold_high(fold=1).replace('fetchpriority="high"',
                                      'fetchpriority="highest"'),
            fold_imgs=1)
    assert codes(r) == ["EH01_fetchpriority_invalid"]


def test_eh01_every_img_checked():
    html = ('<img src="a" fetchpriority="bad1">'
            '<img src="b" fetchpriority="bad2">')
    assert codes(rep(html)) == ["EH01_fetchpriority_invalid",
                                "EH01_fetchpriority_invalid"]


# ==========================================================================
# section 4: EH02 high_below_fold


def test_eh02_high_at_fold_index_fires():
    r = rep(fold_high(fold=3), fold_imgs=3)
    assert "EH02_high_below_fold" in codes(r)


def test_eh02_high_inside_fold_ok():
    html = '<img src="a" fetchpriority="high"><img src="b"><img src="c">'
    assert codes(rep(html, fold_imgs=3)) == []


def test_eh02_severity_is_warning():
    f = rep(fold_high(fold=1), fold_imgs=1)["findings"][0]
    assert f["severity"] == "warning"


def test_eh02_warning_keeps_ok_true():
    assert rep(fold_high(fold=2), fold_imgs=2)["ok"] is True


def test_eh02_fold_boundary_moves_with_fold():
    html = fold_high(fold=4)
    assert "EH02_high_below_fold" in codes(rep(html, fold_imgs=4))
    assert "EH02_high_below_fold" not in codes(rep(html, fold_imgs=5))


def test_eh02_empty_value_is_not_high():
    assert codes(rep('<img src="a"><img src="b" fetchpriority="">',
                     fold_imgs=1)) == []


def test_eh02_high_padded_counts():
    # ' high ' normalises to high; below fold -> fires
    html = '<img src="a"><img src="b"><img src="c" fetchpriority=" high ">'
    assert "EH02_high_below_fold" in codes(rep(html, fold_imgs=2))


def test_eh02_message_names_position_and_fold():
    f = rep(fold_high(fold=3), fold_imgs=3)["findings"][0]
    assert "3" in f["message"] and "fold" in f["message"]


def test_eh02_only_on_high_img():
    html = fold_high(fold=3) + '<img src="z" fetchpriority="high">'
    r = rep(html, fold_imgs=3)
    assert codes(r).count("EH02_high_below_fold") == 2


def test_eh02_non_deferrable_still_fires():
    # an empty-src img is non-deferrable for the WALL, but the misplaced
    # hint is still a misplaced hint
    html = '<img src="a"><img src="b">' + '<img src=" x.png" fetchpriority="high">'
    r = rep(html, fold_imgs=2)
    assert "EH02_high_below_fold" in codes(r)


def test_eh02_pairs_with_il03_domains_distinct():
    # lazy + high below fold: EH02 (placement) without any lazy law here
    html = '<img src="a"><img src="b"><img src="c" loading="lazy" fetchpriority="high">'
    assert "EH02_high_below_fold" in codes(rep(html, fold_imgs=2))


def test_eh02_sorts_after_eh01_same_img():
    html = ('<img src="a"><img src="b">'
            '<img src="c" fetchpriority="high">'
            '<img src="d" fetchpriority="high">')
    r = rep(html, fold_imgs=2)
    assert codes(r) == ["EH02_high_below_fold", "EH02_high_below_fold"]


# ==========================================================================
# section 5: EH03 thumb_first


def test_eh03_thumb_position_zero_fires():
    html = ('<img class="gallery-thumb" src="g.png">'
            '<img class="hero" src="h.png">')
    assert "EH03_thumb_first" in codes(rep(html))


def test_eh03_hero_first_ok():
    html = '<img class="hero" src="h.png"><img class="gallery-thumb" src="g.png">'
    assert codes(rep(html)) == []


def test_eh03_severity_is_warning():
    r = rep('<img class="gallery-thumb" src="g.png">')
    f = [x for x in r["findings"] if x["code"] == "EH03_thumb_first"][0]
    assert f["severity"] == "warning" and r["ok"] is True


def test_eh03_page_level_element_and_zero_line():
    f = rep('<img class="gallery-thumb" src="g.png">')["findings"][0]
    assert f["element"] == "page" and f["line"] == 0 and f["id"] == "page"


def test_eh03_no_imgs_no_finding():
    assert codes(rep("<p>nothing here</p>")) == []


def test_eh03_content_first_ok():
    assert codes(rep('<img src="plain.png">')) == []


def test_eh03_message_quotes_first_img_identity():
    f = rep('<img class="gallery-thumb" src="g.png">')["findings"][0]
    assert "g.png" in f["message"]


def test_eh03_sorts_after_per_image_laws():
    html = ('<img class="gallery-thumb" src="g.png" fetchpriority="bogus">'
            '<img src="b.png">')
    assert codes(rep(html)) == ["EH01_fetchpriority_invalid",
                                "EH03_thumb_first"]


def test_eh03_thumbnail_token_counts():
    assert "EH03_thumb_first" in codes(rep('<img class="thumbnail" src="t.png">'))


def test_eh03_header_ancestor_promotes_to_hero_ok():
    html = "<header><img class=\"gallery-thumb\" src=\"g.png\"></header>"
    assert "EH03_thumb_first" not in codes(rep(html))


def test_eh03_second_thumb_does_not_fire():
    html = '<img class="hero" src="h.png"><img class="gallery-thumb" src="g.png">'
    r = rep(html)
    assert "EH03_thumb_first" not in codes(r)


def test_eh03_with_eager_wall_both_fire():
    html = ('<img class="gallery-thumb" src="g.png">'
            + "".join(f'<img src="i{i}.png">' for i in range(4)))
    r = rep(html, fold_imgs=5)
    assert codes(r) == ["EH03_thumb_first", "EH05_eager_wall"]


def test_eh04_then_eh03_ordering_stable():
    # data: thumb hero at index 0: EH04 per-image first, EH03 after
    html = '<img class="gallery-thumb" src="data:image/png;base64,AAA=">'
    r = rep(html)
    assert codes(r) == ["EH04_data_uri_hero", "EH03_thumb_first"]


# ==========================================================================
# section 6: EH04 data_uri_hero


def test_eh04_data_uri_first_fires():
    r = rep('<img src="data:image/png;base64,iVBORw0KGgo=">')
    assert "EH04_data_uri_hero" in codes(r)


def test_eh04_severity_is_error():
    f = rep('<img src="data:image/png;base64,AAA=">')["findings"][0]
    assert f["severity"] == "error"


def test_eh04_breaks_ok():
    assert rep('<img src="data:image/gif;base64,R0=">')["ok"] is False


def test_eh04_second_img_data_uri_ok():
    html = '<img src="a.png"><img src="data:image/png;base64,AAA=">'
    assert "EH04_data_uri_hero" not in codes(rep(html))


def test_eh04_case_insensitive_scheme():
    assert "EH04_data_uri_hero" in codes(rep('<img src="DATA:image/png,xx">'))


def test_eh04_plain_http_hero_ok():
    assert codes(rep('<img src="https://cdn.example/hero.png">')) == []


def test_eh04_message_mentions_caching():
    f = rep('<img src="data:image/png;base64,AAA=">')["findings"][0]
    assert "cach" in f["message"]


def test_eh04_element_line_attached():
    r = rep('<div>\n  <img src="data:image/png,zz">\n</div>')
    f = r["findings"][0]
    assert f["element"] == "img" and f["line"] == 2


def test_eh04_data_uri_marks_non_deferrable_in_census():
    r = rep('<img src="data:image/png;base64,AAA=">')
    assert r["images"][0]["deferrable"] is False


def test_eh04_data_uri_still_audits_fp():
    html = '<img src="data:image/png;base64,AAA=">'
    # bogus fp on the same element: both laws fire
    html2 = '<img src="data:image/png;base64,AAA=" fetchpriority="x">'
    assert codes(rep(html2)) == ["EH01_fetchpriority_invalid",
                                 "EH04_data_uri_hero"]
    assert codes(rep(html)) == ["EH04_data_uri_hero"]


def test_eh04_with_hero_token_still_fires():
    html = '<img class="hero" src="data:image/png;base64,AAA=">'
    assert "EH04_data_uri_hero" in codes(rep(html))


def test_eh04_pixel_placeholder_ok():
    # 1px tracking data: uri at position 0 is still a data: hero — law is
    # strict: fires regardless of size (auditor wants a real file)
    html = '<img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=">'
    assert "EH04_data_uri_hero" in codes(rep(html))


# ==========================================================================
# section 7: EH05 eager_wall


def test_eh05_five_undeclared_folds_fire():
    html = "".join(f'<img src="i{i}.png">' for i in range(4))
    r = rep(html, fold_imgs=5)
    assert "EH05_eager_wall" in codes(r)


def test_eh05_exactly_wall_size_ok():
    html = "".join(f'<img src="i{i}.png">' for i in range(3))
    assert codes(rep(html, fold_imgs=3)) == []


def test_eh05_severity_is_warning():
    html = "".join(f'<img src="i{i}.png">' for i in range(4))
    f = rep(html, fold_imgs=5)["findings"][0]
    assert f["severity"] == "warning" and f["element"] == "page"


def test_eh05_lazy_imgs_do_not_count():
    html = "".join(f'<img src="i{i}.png" loading="lazy">' for i in range(5))
    assert "EH05_eager_wall" not in codes(rep(html, fold_imgs=5))


def test_eh05_mixed_lazy_eager_counts_only_eager():
    html = ('<img src="a"><img src="b" loading="lazy">'
            '<img src="c"><img src="d" loading="lazy">'
            '<img src="e">')
    assert "EH05_eager_wall" not in codes(rep(html, fold_imgs=5))


def test_eh05_anywhere_high_hint_suppresses():
    html = "".join(f'<img src="i{i}.png">' for i in range(5))
    html += '<img src="deep.png" fetchpriority="high">'
    r = rep(html, fold_imgs=4)
    assert "EH05_eager_wall" not in codes(r)


def test_eh05_low_hint_does_not_suppress():
    html = "".join(f'<img src="i{i}.png">' for i in range(4))
    html += '<img src="x.png" fetchpriority="low">'
    assert "EH05_eager_wall" in codes(rep(html, fold_imgs=5))


def test_eh05_invalid_hint_does_not_suppress():
    html = "".join(f'<img src="i{i}.png">' for i in range(4))
    html += '<img src="x.png" fetchpriority="highest">'
    assert "EH05_eager_wall" in codes(rep(html, fold_imgs=5))


def test_eh05_data_uri_imgs_do_not_count():
    html = "".join('<img src="data:image/png;base64,AA=">' for _ in range(5))
    r = rep(html, fold_imgs=6)
    assert "EH05_eager_wall" not in codes(r)


def test_eh05_below_fold_eager_does_not_count():
    html = '<img src="a">' + "".join(
        f'<img src="i{i}.png">' for i in range(5))
    r = rep(html, fold_imgs=3)
    # 6 imgs total, 3 inside fold: if below-fold eager counted, the wall
    # would see 6; exclusion keeps it at 3 (== wall, not over)
    assert "EH05_eager_wall" not in codes(r)


def test_eh05_message_counts_the_wall():
    html = "".join(f'<img src="i{i}.png">' for i in range(5))
    f = rep(html, fold_imgs=5)["findings"][0]
    assert "5 in-fold images" in f["message"]


def test_eh05_empty_page_quiet():
    assert rep("<p></p>")["findings"] == []


def test_eh05_fold_one_small_page_ok():
    assert codes(rep('<img src="a"><img src="b">', fold_imgs=1)) == []


def test_eh05_eager_declared_counts():
    html = "".join(f'<img src="i{i}.png" loading="eager">' for i in range(4))
    assert "EH05_eager_wall" in codes(rep(html, fold_imgs=5))


# ==========================================================================
# section 8: census + policy booleans


def test_census_fields_exact():
    r = rep('<img class="hero" src="h.png" fetchpriority="high">')
    img = r["images"][0]
    assert sorted(img.keys()) == ["deferrable", "fetchpriority", "id",
                                  "in_fold", "index", "line", "loading",
                                  "role"]


def test_census_declared_values():
    r = rep('<img src="a" loading="lazy" fetchpriority="LOW">')
    img = r["images"][0]
    assert img["loading"] == "lazy" and img["fetchpriority"] == "low"


def test_census_absent_attrs_read_as_auto():
    r = rep('<img src="a">')
    img = r["images"][0]
    assert img["loading"] == "auto" and img["fetchpriority"] == "auto"


def test_census_empty_attr_reads_as_auto():
    r = rep('<img src="a" fetchpriority="">')
    assert r["images"][0]["fetchpriority"] == "auto"


def test_census_in_fold_boundary():
    html = '<img src="a"><img src="b"><img src="c"><img src="d">'
    r = rep(html, fold_imgs=3)
    assert [i["in_fold"] for i in r["images"]] == [True, True, True, False]


def test_census_roles_use_w556_classifier():
    html = ('<img class="gallery-thumb" src="g">'
            '<img class="hero" src="h"><img src="p">')
    r = rep(html)
    assert [i["role"] for i in r["images"]] == ["thumb", "hero", "content"]


def test_high_priority_tally():
    html = ('<img src="a" fetchpriority="high">'
            '<img src="b" fetchpriority="HIGH">')
    assert rep(html)["high_priority"] == 2


def test_eager_in_fold_tally():
    html = '<img src="a"><img src="b" loading="lazy"><img src="c"><img src="d">'
    assert rep(html, fold_imgs=3)["eager_in_fold"] == 2


def test_policy_valid_flag_only_fp_laws():
    html = fold_high(fold=2)
    r = rep(html, fold_imgs=2)
    assert r["policy"]["fetchpriority_valid"] is False
    assert r["policy"]["fold_budget_ok"] is True


def test_policy_budget_flag_thumb_first():
    r = rep('<img class="gallery-thumb" src="g">')
    assert r["policy"]["fetchpriority_valid"] is True
    assert r["policy"]["fold_budget_ok"] is False


def test_policy_both_true_on_clean():
    r = rep('<img class="hero" src="h" fetchpriority="high">')
    assert r["policy"] == {"fetchpriority_valid": True,
                           "fold_budget_ok": True}


def test_empty_page_policy_both_true():
    r = rep("")
    assert r["imgs"] == 0 and r["policy"]["fold_budget_ok"] is True


def test_fold_imgs_echoed():
    assert rep('<img src="a">', fold_imgs=7)["fold_imgs"] == 7


def test_source_echoed():
    assert rep("<img>", source="x.html")["source"] == "x.html"


def test_imgs_counts_all_including_non_deferrable():
    html = '<img src="a"><img src=""><img src="data:image/png,zz">'
    assert rep(html)["imgs"] == 3


# ==========================================================================
# section 9: report shape / determinism


def test_report_top_level_keys():
    r = rep("<img>")
    assert sorted(r.keys()) == ["counts", "eager_in_fold", "findings",
                                "fold_imgs", "high_priority", "images",
                                "imgs", "ok", "policy", "schema", "source"]


def test_finding_keys():
    f = rep('<img src="a" fetchpriority="x">')["findings"][0]
    assert sorted(f.keys()) == ["code", "element", "id", "line", "message",
                                "severity"]


def test_internal_sort_key_stripped():
    for f in rep(fold_high(fold=2), fold_imgs=2)["findings"]:
        assert "_k" not in f


def test_counts_ints_and_by_code():
    html = '<img class="gallery-thumb" src="g" fetchpriority="x">'
    r = rep(html)
    assert r["counts"]["errors"] == 1 and r["counts"]["warnings"] == 1
    assert r["counts"]["by_code"] == {"EH01_fetchpriority_invalid": 1,
                                      "EH03_thumb_first": 1}
    assert codes(r) == ["EH01_fetchpriority_invalid", "EH03_thumb_first"]


def test_ok_true_on_warning_only():
    assert rep('<img class="gallery-thumb" src="g">')["ok"] is True


def test_ok_false_on_error():
    assert rep('<img src="data:image/png;base64,AA=">')["ok"] is False


def test_clean_page_all_green():
    html = ('<img class="hero" src="h.png" loading="eager" fetchpriority="high">'
            '<img class="gallery-thumb" src="g.png" loading="lazy">')
    r = rep(html)
    assert r["ok"] is True and r["findings"] == [] and r["counts"]["errors"] == 0


def test_full_broken_page_every_law():
    html = ('<img class="gallery-thumb" src="data:image/png;base64,AA=" '
            'fetchpriority="highest">'
            + "".join(f'<img src="i{i}.png">' for i in range(4)))
    r = rep(html, fold_imgs=5)
    assert sorted(set(codes(r))) == ["EH01_fetchpriority_invalid",
                                     "EH03_thumb_first",
                                     "EH04_data_uri_hero",
                                     "EH05_eager_wall"]
    assert r["ok"] is False


def test_deterministic_repeat():
    html = fold_high(fold=3) + '<img class="gallery-thumb" src="g">'
    a = json.dumps(rep(html), sort_keys=True)
    b = json.dumps(rep(html), sort_keys=True)
    assert a == b


def test_html_is_never_mutated():
    html = '<img src="a" fetchpriority="x">'
    rep(html)
    assert html == '<img src="a" fetchpriority="x">'


def test_self_closing_and_uppercase_tags():
    r = rep('<IMG SRC="a.png" FETCHPRIORITY="HIGH"><img src="b"/>')
    assert r["images"][0]["fetchpriority"] == "high"


def test_nested_in_header_still_counted():
    html = "<header><img class=\"hero\" src=\"h\"></header>"
    r = rep(html)
    assert r["imgs"] == 1 and r["images"][0]["role"] == "hero"


def test_mixed_content_page():
    html = ('<div class="hero-wrap"><img class="hero" src="h.png" '
            'fetchpriority="high"></div>'
            '<section class="gallery">'
            + "".join(f'<img class="gallery-thumb" src="t{i}.png" loading="lazy">'
                      for i in range(6)) + "</section>")
    r = rep(html, fold_imgs=3)
    assert r["ok"] is True and r["findings"] == []


# ==========================================================================
# section 10: format_report


def test_format_is_string():
    assert isinstance(m.format_report(rep("<img>")), str)


def test_format_header_names_source():
    line = m.format_report(rep("<img>", source="p.html")).splitlines()[0]
    assert "mm2 img eager-hero: p.html" in line


def test_format_placeholder_source():
    assert "<inline>" in m.format_report(rep("<img>"))


def test_format_no_findings_line():
    out = m.format_report(rep('<img class="hero" src="h">'))
    assert "no findings" in out


def test_format_includes_code_and_severity():
    out = m.format_report(rep('<img src="a" fetchpriority="x">'))
    assert "[ERROR] EH01_fetchpriority_invalid" in out


def test_format_page_level_uses_page_word():
    out = m.format_report(rep('<img class="gallery-thumb" src="g">'))
    assert "(page, page)" in out


def test_format_line_level_uses_line_word():
    out = m.format_report(rep('<img src="a" fetchpriority="x">'))
    assert "(line 1, a)" in out


def test_format_verdict_pass_fail():
    assert "-> PASS" in m.format_report(rep('<img class="gallery-thumb" src="g">'))
    assert "-> FAIL" in m.format_report(rep('<img src="data:image/png,AA">'))


def test_format_policy_line():
    out = m.format_report(rep("<img>"))
    assert "fetchpriority_valid=True" in out
    assert "fold_budget_ok=True" in out


def test_format_singular_plural():
    bad = rep('<img src="a" fetchpriority="x">')
    assert "1 error" in m.format_report(bad) and "0 warnings" in m.format_report(bad)
    warn = rep('<img class="gallery-thumb" src="g">')
    assert "1 warning)" in m.format_report(warn)


def test_format_no_clock():
    import re
    out = m.format_report(rep(fold_high(fold=2), fold_imgs=2, source="s"))
    assert not re.search(r"\d{4}-\d{2}-\d{2}", out)


def test_format_fold_stats_in_header():
    out = m.format_report(rep(fold_high(fold=2), fold_imgs=2))
    assert "high=1" in out and "fold=2" in out


# ==========================================================================


def write_page(tmp_path, html, name="page.html"):
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return str(p)


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = m.main(argv)
    return rc, out.getvalue(), err.getvalue()


CLEAN_HTML = ('<img class="hero" src="h.png" loading="eager" '
              'fetchpriority="high">'
              '<img class="gallery-thumb" src="g.png" loading="lazy">')
BAD_FP_HTML = '<img src="a.png" fetchpriority="highest">'
WALL_HTML = "".join(f'<img src="i{i}.png">' for i in range(5))


def test_cli_no_file_usage_error():
    rc, _, err = run_cli([])
    assert rc == 2 and "--file" in err


def test_cli_clean_file_zero(tmp_path):
    rc, out, _ = run_cli(["--file", write_page(tmp_path, CLEAN_HTML)])
    assert rc == 0 and "PASS" in out


def test_cli_error_file_one(tmp_path):
    rc, out, _ = run_cli(["--file", write_page(tmp_path, BAD_FP_HTML)])
    assert rc == 1 and "EH01_fetchpriority_invalid" in out


def test_cli_warning_only_zero(tmp_path):
    rc, out, _ = run_cli(["--file", write_page(tmp_path, WALL_HTML),
                          "--fold-imgs", "5"])
    assert rc == 0 and "EH05_eager_wall" in out


def test_cli_quiet_no_text(tmp_path):
    rc, out, _ = run_cli(["--file", write_page(tmp_path, BAD_FP_HTML),
                          "--quiet"])
    assert rc == 1 and out == ""


def test_cli_json_schema(tmp_path):
    rc, out, _ = run_cli(["--file", write_page(tmp_path, WALL_HTML),
                          "--json"])
    doc = json.loads(out)
    assert rc == 0 and isinstance(doc, list)
    assert doc[0]["schema"] == m.SCHEMA


def test_cli_json_suppresses_text(tmp_path):
    _, out, _ = run_cli(["--file", write_page(tmp_path, BAD_FP_HTML),
                         "--json"])
    assert out.lstrip().startswith("[")


def test_cli_fold_imgs_override(tmp_path):
    _, out2, _ = run_cli(["--file", write_page(tmp_path, WALL_HTML),
                          "--fold-imgs", "1"])
    assert "fold=1" in out2


def test_cli_fold_imgs_zero_usage_error(tmp_path):
    rc, _, err = run_cli(["--file", write_page(tmp_path, "<img>"),
                          "--fold-imgs", "0"])
    assert rc == 2 and "--fold-imgs" in err


def test_cli_missing_file_error(tmp_path):
    rc, _, err = run_cli(["--file", str(tmp_path / "nope.html")])
    assert rc == 2 and "nope.html" in err


def test_cli_multiple_files_json_list(tmp_path):
    a = write_page(tmp_path, CLEAN_HTML, "a.html")
    b = write_page(tmp_path, BAD_FP_HTML, "b.html")
    rc, out, _ = run_cli(["--file", a, "--file", b, "--json"])
    doc = json.loads(out)
    assert rc == 1 and len(doc) == 2
    assert doc[0]["source"].endswith("a.html")
    assert doc[1]["counts"]["errors"] == 1


def test_cli_mixed_rc_one_if_any_error(tmp_path):
    a = write_page(tmp_path, CLEAN_HTML, "a.html")
    b = write_page(tmp_path, BAD_FP_HTML, "b.html")
    rc, _, _ = run_cli(["--file", a, "--file", b, "--quiet"])
    assert rc == 1


def test_cli_repeat_flag_appends(tmp_path):
    args = ["--file", write_page(tmp_path, WALL_HTML, "w.html"),
            "--file", write_page(tmp_path, BAD_FP_HTML, "b.html")]
    _, out, _ = run_cli(args + ["--json"])
    sources = [d["source"] for d in json.loads(out)]
    assert len(sources) == 2


def test_check_files_matches_check_html(tmp_path):
    p = write_page(tmp_path, WALL_HTML)
    file_rep = m.check_files([p], fold_imgs=5)[0]
    direct = m.check_html(WALL_HTML, source=p, fold_imgs=5)
    assert file_rep == direct


def test_check_files_empty_list():
    assert m.check_files([]) == []


def run_subprocess(args):
    return subprocess.run([sys.executable, SCRIPT] + args,
                          capture_output=True, text=True)


def test_subprocess_clean_zero(tmp_path):
    r = run_subprocess(["--file", write_page(tmp_path, CLEAN_HTML)])
    assert r.returncode == 0 and "PASS" in r.stdout


def test_subprocess_error_one(tmp_path):
    r = run_subprocess(["--file", write_page(tmp_path, BAD_FP_HTML)])
    assert r.returncode == 1 and "EH01" in r.stdout


def test_subprocess_no_file_two():
    r = run_subprocess([])
    assert r.returncode == 2 and r.stdout == ""


def test_subprocess_bad_fold_two(tmp_path):
    r = run_subprocess(["--file", write_page(tmp_path, "<img>"),
                        "--fold-imgs", "-3"])
    assert r.returncode == 2


def test_subprocess_json_parses(tmp_path):
    r = run_subprocess(["--file", write_page(tmp_path, WALL_HTML),
                        "--json"])
    assert r.returncode == 0
    assert json.loads(r.stdout)[0]["schema"] == m.SCHEMA


def test_purity_no_network_or_clock_imports():
    src = open(MODULE_PATH, encoding="utf-8").read()
    for banned in ("import requests", "import urllib", "import socket",
                   "import datetime", "time.time", "import random",
                   "subprocess"):
        assert banned not in src, banned


def test_purity_reads_no_files_in_law_functions():
    src = open(MODULE_PATH, encoding="utf-8").read()
    laws = src[src.index("def hero_findings"):src.index("def check_files")]
    assert "open(" not in laws


def test_no_split_lane_literals():
    src = open(MODULE_PATH, encoding="utf-8").read().lower()
    for frag in ("glass" + "thorn", "l2" + "-glassthorn"):
        assert frag not in src, frag


def test_air_gap_no_lane_words():
    src = open(MODULE_PATH, encoding="utf-8").read().lower()
    for word in ("glassthorn", "consulting", "sow-", "192.168", "probate"):
        assert word not in src, word


def test_air_gap_no_private_ip_prefixes():
    src = open(MODULE_PATH, encoding="utf-8").read()
    for octet in ("192.168.", "10.42.", "172.16."):
        assert octet not in src


def test_pyflakes_clean():
    r = subprocess.run([sys.executable, "-m", "pyflakes", MODULE_PATH],
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout == "", r.stdout


def test_scans_real_site_page_deterministically():
    page = os.path.join(HERE, "site", "index.html")
    if not os.path.isfile(page):
        pytest.skip("site/index.html not present")
    html = open(page, encoding="utf-8", errors="replace").read()
    a = json.dumps(m.check_html(html, source="index.html"), sort_keys=True)
    b = json.dumps(m.check_html(html, source="index.html"), sort_keys=True)
    assert a == b
    assert m.check_html(html)["schema"] == m.SCHEMA


def test_uses_scanned_record_index_for_fold():
    html = '<img src="a"><img src=""><img src="c"><img src="d">'
    r = rep(html, fold_imgs=3)
    assert r["images"][3]["in_fold"] is False


def test_lazy_hero_from_w556_not_double_reported():
    html = '<img class="hero" src="h.png" loading="lazy">'
    assert rep(html)["findings"] == []


def test_offscreen_thumb_from_w556_not_double_reported():
    html = ('<img class="hero" src="h" fetchpriority="high">'
            '<img src="b.png">'
            '<img class="gallery-thumb" src="g.png">')
    r = rep(html, fold_imgs=2)
    assert codes(r) == []

