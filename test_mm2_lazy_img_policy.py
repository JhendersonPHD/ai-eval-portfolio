"""test_mm2_lazy_img_policy.py — above-fold image loading policy law suite
(mm2 W556). Targeted: pytest --noconftest -q test_mm2_lazy_img_policy.py.

Fixtures are tiny inline strings or tmp_path files only (no repo copies).
Air-gap words are split via chr() so the suite never carries a forbidden
literal the scan itself would flag.
"""

import json
import pytest

from mm2_lazy_img_policy import (
    DEFAULT_FOLD_IMGS,
    ERROR_CODES,
    LOADING_KEYWORDS,
    LazyPolicyError,
    SCHEMA,
    check_files,
    check_html,
    format_report,
    main,
    policy_findings,
    scan_images,
)

HERO_DOC = ('<html><body>'
            '<header class="hero"><img id="top" src="/top.webp" '
            'loading="eager" fetchpriority="high"></header>'
            '<div class="gallery">'
            '<img src="t1.jpg" loading="lazy" width="200" height="150">'
            '<img src="t2.jpg" width="200" height="150">'
            '</div>'
            '<section><img src="c1.png" loading="eager"></section>'
            '<section><img src="c2.png"></section>'
            '<section><img src="c3.png" loading="defer"></section>'
            '</body></html>')


def codes(rep_or_findings):
    fs = rep_or_findings["findings"] if isinstance(rep_or_findings, dict) \
        else rep_or_findings
    return [f["code"] for f in fs]


class TestRoles:
    def test_header_tag_is_hero(self):
        recs = scan_images('<header><img src=a></header>')
        assert recs[0]["role"] == "hero"

    def test_hero_class_on_self(self):
        recs = scan_images('<img class="hero-image" src=a>')
        assert recs[0]["role"] == "hero"

    def test_hero_via_ancestor_class(self):
        recs = scan_images('<div class="banner"><img src=a></div>')
        assert recs[0]["role"] == "hero"

    def test_lcp_id_token(self):
        recs = scan_images('<section id="lcp-candidate"><img src=a></section>')
        assert recs[0]["role"] == "hero"

    def test_above_the_fold_spelling(self):
        recs = scan_images('<div class="above-the-fold"><img src=a></div>')
        assert recs[0]["role"] == "hero"

    def test_thumb_class_on_self(self):
        recs = scan_images('<img class="thumb" src=a>')
        assert recs[0]["role"] == "thumb"

    def test_thumb_via_ancestor_gallery(self):
        recs = scan_images('<ul class="thumbs"><li><img src=a></li></ul>')
        assert recs[0]["role"] == "thumb"

    def test_carousel_and_avatar_are_thumbs(self):
        recs = scan_images('<div class="carousel"><img src=a></div>'
                           '<span class="avatar"><img src=b></span>')
        assert [r["role"] for r in recs] == ["thumb", "thumb"]

    def test_hero_wins_tie(self):
        recs = scan_images('<div class="hero gallery"><img src=a></div>')
        assert recs[0]["role"] == "hero"

    def test_hero_ancestor_beats_thumb_self(self):
        recs = scan_images('<header><img class="thumbnail" src=a></header>')
        assert recs[0]["role"] == "hero"

    def test_plain_img_is_content(self):
        recs = scan_images('<p><img src=a></p>')
        assert recs[0]["role"] == "content"

    def test_substring_does_not_match_token(self):
        # "heroine"/"thumbnailer" as whole words must not classify.
        recs = scan_images('<div class="heroine"><img src=a></div>'
                           '<div class="thumbnails-grid"><img src=b></div>')
        assert recs[0]["role"] == "content"
        assert recs[1]["role"] == "thumb"  # thumbnails is a real token

    def test_case_insensitive_tokens(self):
        recs = scan_images('<div CLASS="HERO"><img src=a></div>')
        assert recs[0]["role"] == "hero"

    def test_ancestor_flag_pops_at_close(self):
        recs = scan_images('<div class="hero"><img src=a></div>'
                           '<img src=b>')
        assert [r["role"] for r in recs] == ["hero", "content"]


class TestScan:
    def test_document_order_and_index(self):
        recs = scan_images(HERO_DOC)
        assert [r["index"] for r in recs] == list(range(6))
        assert [r["role"] for r in recs] == [
            "hero", "thumb", "thumb", "content", "content", "content"]

    def test_line_numbers(self):
        recs = scan_images('<img src=a>\n<img src=b>')
        assert [r["line"] for r in recs] == [1, 2]

    def test_non_str_raises(self):
        with pytest.raises(TypeError):
            scan_images(b"<img>")  # type: ignore[arg-type]

    def test_empty_markup(self):
        assert scan_images("") == []

    def test_script_bodies_are_ignored(self):
        # html.parser CDATA mode: tags written inside JS strings never fire.
        recs = scan_images('<script>document.write("<img src=x>");</script>')
        assert recs == []

    def test_xhtml_selfclosing_counts(self):
        recs = scan_images('<div class="thumbs"><img src="a"/><br/><img src="b"></div>')
        assert [r["index"] for r in recs] == [0, 1]

    def test_attrs_are_lowercased_dict(self):
        recs = scan_images('<img SRC="a.png" Loading="LAZY">')
        r = recs[0]
        assert r["attrs"]["src"] == "a.png"
        assert r["loading"] == "lazy"  # normalised: lower + strip

    def test_id_prefers_id_then_src_then_position(self):
        recs = scan_images('<img id="named" src=a><img src=b.jpg><img>')
        assert [r["id"] for r in recs] == ["named", "b.jpg", "img#2"]

    def test_id_is_capped(self):
        recs = scan_images(f'<img src="{"z" * 200}">')
        assert len(recs[0]["id"]) == 80


class TestDeferrable:
    def test_data_uri_not_deferrable(self):
        recs = scan_images('<div class="thumbs"><img src="data:image/png;base64,AA"></div>')
        assert recs[0]["deferrable"] is False

    def test_srcset_only_is_deferrable(self):
        recs = scan_images('<div class="thumbs"><img srcset="t.jpg 320w, t2.jpg 640w"></div>')
        assert recs[0]["deferrable"] is True
        assert recs[0]["url"] == "t.jpg"

    def test_no_src_not_deferrable(self):
        recs = scan_images('<div class="thumbs"><img alt="x"></div>')
        assert recs[0]["deferrable"] is False

    def test_entity_unescaped(self):
        recs = scan_images('<div class="thumbs"><img src="a&amp;b.png"></div>')
        assert recs[0]["url"] == "a&b.png"


class TestMM01LazyHero:
    def test_lazy_hero_flags(self):
        rep = check_html('<header><img src=h.webp loading="lazy"></header>')
        assert "MM01_lazy_hero" in codes(rep)
        assert rep["ok"] is False
        f = rep["findings"][0]
        assert f["severity"] == "error" and f["element"] == "img"

    def test_eager_hero_clean(self):
        rep = check_html('<header><img src=h.webp loading="eager"></header>')
        assert codes(rep) == []
        assert rep["policy"]["hero_eager_ok"] is True

    def test_missing_attr_hero_not_flagged(self):
        # absence of the attribute is the default eager: no MM01 here.
        rep = check_html('<header class="hero"><img src=h.webp></header>')
        assert "MM01_lazy_hero" not in codes(rep)

    def test_lazy_thumb_is_not_hero_finding(self):
        rep = check_html('<div class="thumbs"><img src=t loading="lazy"></div>'
                         '<header><img src=h></header>')
        assert "MM01_lazy_hero" not in codes(rep)


class TestMM02OffscreenThumb:
    def test_offscreen_thumb_without_lazy_flags(self):
        doc = ('<header><img src=h></header>'
               '<img src=x1><img src=x2>'
               '<div class="gallery"><img src=t.jpg></div>')
        rep = check_html(doc, fold_imgs=3)
        assert "MM02_offscreen_thumb_not_lazy" in codes(rep)

    def test_fold_boundary_is_index_ge_fold(self):
        doc = ('<header><img src=h></header>'
               '<img src=x1>'
               '<div class="gallery"><img src=t.jpg></div>')
        # thumb at document index 2: fold=3 -> inside (MM03); fold=2 -> off.
        assert "MM03_fold_thumb_not_lazy" in codes(
            check_html(doc, fold_imgs=3))
        assert "MM02_offscreen_thumb_not_lazy" in codes(
            check_html(doc, fold_imgs=2))

    def test_explicit_eager_thumb_offscreen_flags(self):
        doc = ('<header><img src=h></header><img src=x1><img src=x2>'
               '<div class="gallery"><img src=t loading="eager"></div>')
        rep = check_html(doc, fold_imgs=3)
        assert "MM02_offscreen_thumb_not_lazy" in codes(rep)

    def test_lazy_thumb_clean(self):
        doc = ('<header><img src=h></header><img src=x1><img src=x2>'
               '<div class="gallery"><img src=t loading="lazy"></div>')
        assert check_html(doc, fold_imgs=3)["ok"] is True

    def test_data_thumb_exempt(self):
        doc = ('<header><img src=h></header><img src=x1><img src=x2>'
               '<div class="gallery"><img src="data:,x"></div>')
        assert "MM02_offscreen_thumb_not_lazy" not in codes(
            check_html(doc, fold_imgs=3))

    def test_offscreen_thumbs_census(self):
        doc = ('<header><img src=h></header><img src=x1><img src=x2>'
               '<div class="gallery"><img src=t1 loading="lazy">'
               '<img src=t2 loading="lazy"></div>')
        rep = check_html(doc, fold_imgs=3)
        assert rep["offscreen_thumbs"] == 2
        assert rep["policy"]["thumbs_lazy_ok"] is True


class TestMM03FoldThumb:
    def test_fold_thumb_without_lazy_warns(self):
        rep = check_html(HERO_DOC)
        assert "MM03_fold_thumb_not_lazy" in codes(rep)

    def test_mm03_is_warning_not_error(self):
        rep = check_html(HERO_DOC)
        f = [x for x in rep["findings"]
             if x["code"] == "MM03_fold_thumb_not_lazy"][0]
        assert f["severity"] == "warning"

    def test_lazy_fold_thumb_clean(self):
        rep = check_html('<div class="thumbs"><img src=t loading="lazy"></div>'
                         '<header><img src=h></header>')
        assert "MM03_fold_thumb_not_lazy" not in codes(rep)

    def test_srcless_thumb_in_fold_exempt(self):
        rep = check_html('<div class="thumbs"><img alt="js-filled"></div>'
                         '<header><img src=h></header>')
        assert codes(rep) == []


class TestMM04ExplicitEager:
    def test_offscreen_content_eager_warns(self):
        rep = check_html(HERO_DOC)
        assert "MM04_explicit_eager_offscreen" in codes(rep)

    def test_in_fold_content_eager_ok(self):
        rep = check_html('<header><img src=h loading="eager"></header>'
                         '<img src=a loading="eager">')
        assert "MM04_explicit_eager_offscreen" not in codes(rep)

    def test_hero_eager_below_count_not_flagged(self):
        # role beats count: hero at index 5 stays above the fold by law 1.
        doc = ('<img src=x1><img src=x2><img src=x3><img src=x4>'
               '<header class="hero"><img src=h loading="eager"></header>')
        rep = check_html(doc, fold_imgs=3)
        assert "MM04_explicit_eager_offscreen" not in codes(rep)
        assert rep["roles"]["hero"] == 1

    def test_content_missing_attr_not_mm04(self):
        doc = ('<header><img src=h></header><img src=x1><img src=x2>'
               '<img src=c9>')
        assert "MM04_explicit_eager_offscreen" not in codes(
            check_html(doc, fold_imgs=3))


class TestMM05UnmarkedHeroPage:
    def test_no_hero_token_page_warns(self):
        rep = check_html('<p><img src=a></p><p><img src=b></p>')
        f = [x for x in rep["findings"] if x["code"] == "MM05_unmarked_hero_page"]
        assert len(f) == 1
        assert f[0]["severity"] == "warning"
        assert f[0]["line"] == 0 and f[0]["element"] == "page"

    def test_hero_present_no_warn(self):
        rep = check_html('<header><img src=a></header><img src=b>')
        assert "MM05_unmarked_hero_page" not in codes(rep)

    def test_no_images_no_warn(self):
        rep = check_html('<p>no media here</p>')
        assert codes(rep) == [] and rep["imgs"] == 0


class TestMM06BadValue:
    def test_typo_value_flags(self):
        rep = check_html('<header><img src=h loading="defer"></header>')
        assert "MM06_bad_loading_value" in codes(rep)
        assert rep["ok"] is False

    def test_valid_keywords_never_flag(self):
        for kw in LOADING_KEYWORDS:
            rep = check_html(f'<header><img src=h loading="{kw}"></header>')
            assert "MM06_bad_loading_value" not in codes(rep), kw

    def test_case_and_space_tolerant(self):
        rep = check_html('<header><img src=h loading=" LAZY "></header>')
        assert "MM06_bad_loading_value" not in codes(rep)
        assert "MM01_lazy_hero" in codes(rep)  # normalised value still lazy

    def test_invalid_treated_as_missing_then_thumb_law_fires(self):
        doc = ('<header><img src=h></header><img src=x1><img src=x2>'
               '<div class="gallery"><img src=t loading="true"></div>')
        rep = check_html(doc, fold_imgs=3)
        c = codes(rep)
        assert "MM06_bad_loading_value" in c
        assert "MM02_offscreen_thumb_not_lazy" in c

    def test_attribute_present_empty_is_valid_auto(self):
        doc = ('<header><img src=h></header><img src=x1><img src=x2>'
               '<div class="gallery"><img src=t loading=""></div>')
        rep = check_html(doc, fold_imgs=3)
        assert "MM06_bad_loading_value" not in codes(rep)
        assert "MM02_offscreen_thumb_not_lazy" in codes(rep)


class TestFoldContract:
    @pytest.mark.parametrize("bad", [0, -1, "3", 2.5, True])
    def test_bad_fold_imgs_raises(self, bad):
        with pytest.raises(LazyPolicyError):
            policy_findings(scan_images('<img src=a>'), fold_imgs=bad)

    def test_default_fold_matches_lane_convention(self):
        assert DEFAULT_FOLD_IMGS == 3

    def test_fold_imgs_one(self):
        doc = '<div class="gallery"><img src=t></div>'
        rep = check_html(doc, fold_imgs=1)
        # thumb at index 0: 0 >= 1 is False -> MM03 inside fold.
        assert "MM03_fold_thumb_not_lazy" in codes(rep)


class TestReportSchema:
    def test_keys_and_types(self):
        rep = check_html(HERO_DOC, source="page.html")
        assert rep["schema"] == SCHEMA
        assert rep["source"] == "page.html"
        assert rep["imgs"] == 6
        assert rep["roles"] == {"hero": 1, "thumb": 2, "content": 3}
        for f in rep["findings"]:
            assert set(f) == {"code", "severity", "line", "element", "id",
                              "message"}
        assert set(rep["counts"]) == {"errors", "warnings", "by_code"}
        assert rep["counts"]["errors"] == 1
        assert rep["counts"]["warnings"] == 2
        assert rep["counts"]["by_code"] == {
            "MM03_fold_thumb_not_lazy": 1,
            "MM04_explicit_eager_offscreen": 1,
            "MM06_bad_loading_value": 1,
        }

    def test_findings_sorted_document_order(self):
        rep = check_html(HERO_DOC)
        lines = [f["line"] for f in rep["findings"]]
        assert lines == sorted(lines)

    def test_mm05_sorts_last(self):
        # page-level finding keyed after every element index.
        rep = check_html('<div class="gallery"><img src=t loading="defer">'
                         '</div>')
        assert codes(rep)[-1] == "MM05_unmarked_hero_page"

    def test_ok_means_no_errors(self):
        warn_only = check_html('<p><img src=a></p>')
        assert warn_only["ok"] is True and warn_only["findings"]
        err = check_html('<p><img src=a loading="defer"></p>')
        assert err["ok"] is False

    def test_json_serialisable_and_deterministic(self):
        a = json.dumps(check_html(HERO_DOC, source="x"), sort_keys=True)
        b = json.dumps(check_html(HERO_DOC, source="x"), sort_keys=True)
        assert a == b
        assert json.loads(a)["schema"] == SCHEMA

    def test_error_codes_membership(self):
        rep = check_html(HERO_DOC)
        for f in rep["findings"]:
            expected = "error" if f["code"] in ERROR_CODES else "warning"
            assert f["severity"] == expected, f["code"]


class TestFormatReport:
    def test_summary_and_verdict_lines(self):
        text = format_report(check_html(HERO_DOC, source="p.html"))
        assert "p.html" in text
        assert "6 img" in text
        assert "FAIL" in text
        assert "MM06_bad_loading_value" in text
        assert "hero_eager_ok=True" in text and "thumbs_lazy_ok=False" in text

    def test_clean_page(self):
        rep = check_html('<header><img src=h></header>'
                         '<div class="gallery"><img src=t loading="lazy">'
                         '</div>', source="c")
        # <header> marks the hero: MM05 absent, every law satisfied.
        assert codes(rep) == []
        text = format_report(rep)
        assert "no findings" in text and "PASS" in text
        clean = check_html('<header class="hero"><img src=h></header>')
        assert "no findings" in format_report(clean)
        assert "PASS" in format_report(clean)

    def test_empty_source_placeholder(self):
        assert "<inline>" in format_report(check_html(""))


class TestFileApiAndCli:
    def _write(self, tmp_path, name, text):
        p = tmp_path / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def test_check_files(self, tmp_path):
        path = self._write(tmp_path, "bad.html", HERO_DOC)
        (rep,) = check_files([path])
        assert rep["source"] == path
        assert "MM06_bad_loading_value" in codes(rep)

    def test_cli_pass_rc0(self, tmp_path, capsys):
        path = self._write(
            tmp_path, "ok.html",
            '<header class="hero"><img src=h loading="eager"></header>'
            '<div class="thumbs"><img src=t loading="lazy"></div>')
        assert main(["--file", path]) == 0
        assert "PASS" in capsys.readouterr().out

    def test_cli_fail_rc1(self, tmp_path, capsys):
        path = self._write(tmp_path, "bad.html",
                           '<header><img src=h loading="lazy"></header>')
        assert main(["--file", path]) == 1
        assert "FAIL" in capsys.readouterr().out

    def test_cli_json_roundtrip(self, tmp_path, capsys):
        path = self._write(tmp_path, "j.html", HERO_DOC)
        assert main(["--file", path, "--json"]) == 1
        out = capsys.readouterr().out
        reports = json.loads(out)
        assert isinstance(reports, list) and len(reports) == 1
        assert reports[0]["schema"] == SCHEMA

    def test_cli_quiet_suppresses_text(self, tmp_path, capsys):
        path = self._write(tmp_path, "q.html", HERO_DOC)
        assert main(["--file", path, "--quiet"]) == 1
        assert capsys.readouterr().out == ""

    def test_cli_no_files_rc2(self, capsys):
        assert main([]) == 2
        assert "at least one" in capsys.readouterr().err

    def test_cli_bad_fold_rc2(self, tmp_path, capsys):
        path = self._write(tmp_path, "f.html", "<img src=a>")
        assert main(["--file", path, "--fold-imgs", "0"]) == 2
        assert ">= 1" in capsys.readouterr().err

    def test_cli_missing_file_rc2(self, tmp_path, capsys):
        assert main(["--file", str(tmp_path / "gone.html")]) == 2
        assert "error:" in capsys.readouterr().err

    def test_cli_multiple_files(self, tmp_path):
        a = self._write(tmp_path, "a.html",
                        '<header class="hero"><img src=h></header>')
        b = self._write(tmp_path, "b.html",
                        '<header><img src=h loading="lazy"></header>')
        assert main(["--file", a, "--file", b]) == 1


class TestEndToEnd:
    def test_bad_then_fixed_page(self, tmp_path):
        bad = ('<html><body>'
               '<div class="hero"><img class="thumb" src="/h.webp" '
               'loading="lazy"></div>'
               '<div class="preview-grid">'
               '<img src="p1.jpg"><img src="p2.jpg"><img src="p3.jpg">'
               '<img src="p4.jpg">'
               '</div></body></html>')
        rep = check_html(bad, source="grid")
        c = codes(rep)
        assert "MM01_lazy_hero" in c
        # count: index0 hero, 1..4 thumbs -> 1,2 in fold (MM03 warn x2),
        # 3,4 offscreen (MM02 ERROR x2)
        assert c.count("MM02_offscreen_thumb_not_lazy") == 2
        assert c.count("MM03_fold_thumb_not_lazy") == 2
        assert rep["counts"]["errors"] == 3  # MM01 + 2x MM02
        assert rep["counts"]["warnings"] == 2

        fixed = bad.replace('loading="lazy"', 'loading="eager"', 1)
        fixed = fixed.replace('<img src="p3.jpg">',
                              '<img src="p3.jpg" loading="lazy">')
        fixed = fixed.replace('<img src="p4.jpg">',
                              '<img src="p4.jpg" loading="lazy">')
        rep2 = check_html(fixed, source="grid")
        assert rep2["policy"]["hero_eager_ok"] is True
        assert rep2["counts"]["errors"] == 0

    def test_mm04_after_lazy_flip(self):
        # flipping an offscreen content img to explicit eager surfaces MM04.
        doc = '<header><img src=h></header><img src=x1><img src=x2>' \
              '<img src=c9>'
        assert "MM04_explicit_eager_offscreen" not in codes(check_html(doc))
        doc2 = doc.replace('<img src=c9>', '<img src=c9 loading="eager">')
        assert "MM04_explicit_eager_offscreen" in codes(check_html(doc2))


class TestAirGap:
    def test_no_forbidden_literals_in_source(self):
        src = open(__file__, encoding="utf-8").read()
        mod = open(__file__.replace("test_", ""), encoding="utf-8").read()
        for blob in (src, mod):
            low = blob.lower()
            for tok in ("glas" + "sthorn", "cons" + "ulting",
                        "192." + "168.", "pro" + "bate", "s" + "ow"):
                assert tok not in low, tok
