"""Tests for mm2_poster_alt_lint - alt/poster description CONTENT laws PA01-PA10."""
import json

import pytest

import mm2_poster_alt_lint as m


def codes(report):
    return [f["code"] for f in report["findings"]]


def img(src, alt=None, extra=""):
    attr = "" if alt is None else f' alt="{alt}"'
    return f'<img src="{src}"{attr}{extra}>'


def video(poster=None, name=None, attr="aria-label", extra=""):
    p = "" if poster is None else f' poster="{poster}"'
    n = "" if name is None else f' {attr}="{name}"'
    return f"<video{p}{n}{extra}></video>"


CLEAN = "Latency cliff at the p99 tail of the kv cache"


# ------------------------------------------------------------- token helpers
class TestContentTokens:
    @pytest.mark.parametrize("text,expected", [
        ("Latency Cliff", ["latency", "cliff"]),
        ("Poster frame: Latency Cliff", ["latency", "cliff"]),
        ("Chart image", []),
        ("Image of chart", []),
        ("Selected video poster frame", []),
        ("", []),
        (None, []),
        ("   ", []),
        ("a I x", []),
        ("ROC curve", ["roc"]),
        ("the of and is", []),
        ("Latency latency", ["latency", "latency"]),
        ("CS 31 MTP acceptance", ["cs", "31", "mtp", "acceptance"]),
    ])
    def test_role_and_filler_words_do_not_survive(self, text, expected):
        assert m.content_tokens(text) == expected

    def test_single_character_tokens_are_dropped(self):
        assert m.content_tokens("x latency y") == ["latency"]

    def test_case_and_punctuation_are_irrelevant(self):
        assert m.content_tokens("LATENCY--cliff!!") == ["latency", "cliff"]


class TestAssetTokens:
    @pytest.mark.parametrize("src,expected", [
        ("media/hooks/kv_slo_latency_cliff_hook.webp",
         ["kv", "slo", "latency", "cliff", "hook"]),
        ("media/hooks/CUA-Ruler_Bench-hook-12s.webp",
         ["cua", "ruler", "bench", "hook", "12s"]),
        ("a.png?v=2#frag", []),
        ("noext", ["noext"]),
        ("dir.with.dot/name.png", ["name"]),
        ("", []),
        (None, []),
        ("   ", []),
        ("data:image/png;base64,AAAA", []),
        ("DATA:image/gif;base64,AAAA", []),
    ])
    def test_stem_tokens(self, src, expected):
        assert m.asset_tokens(src) == expected

    def test_single_character_stem_tokens_are_dropped(self):
        assert m.asset_tokens("a.b.png") == []

    def test_query_and_fragment_are_stripped_before_the_stem(self):
        assert m.asset_tokens("x/latency-cliff.png?w=10#top") == \
            ["latency", "cliff"]


class TestIsSlugEcho:
    @pytest.mark.parametrize("text,src", [
        ("Latency Cliff Kv Slo Hook", "kv_slo_latency_cliff_hook.webp"),
        ("Poster frame: Lipsync Seam Flicker Hud",
         "h3ve_lipsync_seam_flicker_hud.webp"),
        ("Cua Ruler Bench", "cua-ruler-bench-hook-12s.webp"),
        ("Rag Injection Fuzz", "rag-injection-fuzz-amber-chunk-hook.webp"),
    ])
    def test_permutations_and_subsets_of_the_stem_are_echoes(self, text, src):
        assert m.is_slug_echo(text, src) is True

    @pytest.mark.parametrize("text,src", [
        ("Latency cliff at the p99 tail", "kv_slo_latency_cliff_hook.webp"),
        ("Roc curve of the sweep", "roc-curve.webp"),
    ])
    def test_a_real_description_is_not_an_echo(self, text, src):
        assert m.is_slug_echo(text, src) is False

    def test_one_stem_token_alone_is_below_the_default_floor(self):
        assert m.is_slug_echo("Cua", "cua-ruler-bench-hook.webp") is False

    def test_min_overlap_one_admits_a_single_token(self):
        assert m.is_slug_echo("Cua", "cua-ruler-bench-hook.webp", 1) is True

    def test_min_overlap_three_rejects_a_two_token_echo(self):
        assert m.is_slug_echo("Cua Ruler", "cua-ruler-bench-hook.webp",
                              3) is False

    def test_role_words_do_not_count_towards_the_floor(self):
        # "poster frame" is role vocabulary, so only one content token remains.
        assert m.is_slug_echo("Poster frame Cua",
                              "cua-ruler-bench.webp") is False

    def test_data_uri_src_can_never_echo(self):
        assert m.is_slug_echo("Latency Cliff", "data:image/png;base64,AA") \
            is False


# ------------------------------------------------------------------ the laws
class TestPA01Missing:
    def test_img_without_alt(self):
        r = m.check_markup(img("media/charts/a.png"))
        assert codes(r) == [m.PA_MISSING]
        assert r["records"][0]["state"] == "missing"
        assert r["census"]["alt_missing"] == 1
        assert r["errors"] == 1

    def test_blank_src_attribute_still_counts_as_missing_alt(self):
        r = m.check_markup('<img src="" alt="">')
        assert codes(r) == [m.PA_BLANK]

    def test_data_src_is_read_when_src_is_absent(self):
        r = m.check_markup('<img data-src="media/a.png">')
        assert codes(r) == [m.PA_MISSING]
        assert r["records"][0]["src"] == "media/a.png"


class TestPA02BlankUndeclared:
    @pytest.mark.parametrize("alt", ["", "   ", "\t\n "])
    def test_blank_alt_without_declaration(self, alt):
        r = m.check_markup(img("media/charts/c.png", alt))
        assert codes(r) == [m.PA_BLANK]
        assert r["records"][0]["state"] == "blank"
        assert r["census"]["alt_blank"] == 1


class TestPA03SlugEcho:
    def test_reordered_stem_tokens(self):
        r = m.check_markup(img("media/kv_slo_latency_cliff_hook.webp",
                              "Latency Cliff Kv Slo Hook"))
        assert codes(r) == [m.PA_SLUG_ECHO]
        assert r["census"]["slug_echo"] == 1

    def test_truncated_stem_tokens(self):
        r = m.check_markup(img("media/cua-ruler-bench-hook-12s.webp",
                              "Cua Ruler Bench"))
        assert codes(r) == [m.PA_SLUG_ECHO]

    def test_echo_suppresses_the_terse_warning(self):
        # Two content tokens clear the terse floor, and the echo law returns
        # early, so exactly one finding is emitted.
        r = m.check_markup(img("media/cua-ruler-bench-hook.webp",
                              "Cua Ruler"))
        assert codes(r) == [m.PA_SLUG_ECHO]

    def test_verbatim_stem_flag_marks_the_w338_e1_overlap(self):
        r = m.check_markup(img("media/kv_slo_latency_cliff_hook.webp",
                              "Poster frame kv_slo_latency_cliff_hook"))
        assert r["records"][0]["verbatim_stem"] is True
        assert r["census"]["verbatim_stem"] == 1

    def test_permuted_echo_is_not_verbatim(self):
        r = m.check_markup(img("media/kv_slo_latency_cliff_hook.webp",
                              "Latency Cliff Kv Slo Hook"))
        assert r["records"][0]["verbatim_stem"] is False

    def test_extension_token_is_census_only(self):
        r = m.check_markup(img("media/a.png", "Chart of latency.webp"))
        assert r["records"][0]["extension_token"] is True
        assert r["census"]["extension_token"] == 1
        assert m.PA_SLUG_ECHO not in codes(r)


class TestPA04Boilerplate:
    @pytest.mark.parametrize("alt", [
        "Selected video poster frame",
        "Chart image",
        "Poster frame for the video",
        "Image of chart",
        "Photo of a photograph placeholder",
        "poster",
        "the of and",
    ])
    def test_medium_only_alts(self, alt):
        r = m.check_markup(img("media/charts/a.png", alt))
        assert codes(r) == [m.PA_BOILERPLATE]
        assert r["census"]["boilerplate_only"] == 1

    def test_boilerplate_beats_slug_echo(self):
        # Zero content tokens: the boilerplate law fires first and returns.
        r = m.check_markup(img("media/poster-frame.webp", "poster frame"))
        assert codes(r) == [m.PA_BOILERPLATE]

    def test_boilerplate_does_not_also_warn_terse(self):
        r = m.check_markup(img("media/a.png", "Chart image"))
        assert m.PA_TERSE not in codes(r)


class TestPA05Terse:
    def test_one_content_token_warns(self):
        r = m.check_markup(img("media/a.png", "Screenshot of the dashboard"))
        assert codes(r) == [m.PA_TERSE]
        assert r["errors"] == 0
        assert r["warnings"] == 1

    def test_repeated_token_counts_once(self):
        r = m.check_markup(img("media/a.png", "Latency latency latency"))
        assert codes(r) == [m.PA_TERSE]

    def test_two_content_tokens_are_clean(self):
        r = m.check_markup(img("media/a.png", CLEAN))
        assert r["ok"] is True

    def test_min_content_tokens_one_disables_the_law(self):
        r = m.check_markup(img("media/a.png", "Screenshot of the dashboard"),
                           min_content_tokens=1)
        assert r["ok"] is True

    def test_min_content_tokens_three_flags_a_two_token_alt(self):
        r = m.check_markup(img("media/a.png", "Latency cliff"),
                           min_content_tokens=3)
        assert codes(r) == [m.PA_TERSE]
        assert r["bounds"]["min_content_tokens"] == 3


class TestPA06PosterNameMissing:
    def test_poster_without_any_name(self):
        r = m.check_markup(video("media/p.webp"))
        assert codes(r) == [m.PA_POSTER_NO_NAME]
        assert r["records"][0]["state"] == "missing"
        assert r["census"]["names_missing"] == 1

    @pytest.mark.parametrize("attr", ["aria-label", "aria-labelledby",
                                      "title"])
    def test_each_name_attribute_satisfies_presence(self, attr):
        r = m.check_markup(video("media/p.webp", "Latency cliff at p99",
                                 attr=attr))
        assert m.PA_POSTER_NO_NAME not in codes(r)

    def test_blank_name_attribute_is_not_a_name(self):
        r = m.check_markup(video("media/p.webp", "   "))
        assert codes(r) == [m.PA_POSTER_NO_NAME]

    def test_video_without_a_poster_attribute_is_not_graded(self):
        # A missing poster attribute belongs to media_poster_paths_cli.
        r = m.check_markup(video(None))
        assert r["ok"] is True
        assert r["census"]["videos_with_poster"] == 0

    def test_labelledby_name_is_not_content_graded(self):
        r = m.check_markup(video("media/p.webp", "cap-1",
                                 attr="aria-labelledby"))
        assert r["ok"] is True
        assert r["records"][0]["state"] == "labelledby"
        assert r["census"]["names_via_labelledby"] == 1

    def test_aria_label_wins_over_title(self):
        r = m.check_markup(
            '<video poster="media/p.webp" title="Poster frame for the video" '
            'aria-label="Latency cliff at the p99 tail"></video>')
        assert r["ok"] is True
        assert r["records"][0]["name_source"] == "aria-label"


class TestPA07PosterBoilerplate:
    def test_medium_only_poster_name(self):
        r = m.check_markup(video("media/p.webp", "Poster frame for the video"))
        assert codes(r) == [m.PA_POSTER_BOILERPLATE]


class TestPA08PosterSlugEcho:
    def test_poster_name_is_the_poster_file_name(self):
        r = m.check_markup(video("media/hooks/cua-ruler-bench-hook-12s.webp",
                                 "Cua Ruler Bench"))
        assert codes(r) == [m.PA_POSTER_SLUG_ECHO]
        assert r["census"]["slug_echo"] == 1

    def test_poster_name_is_not_compared_to_a_video_src(self):
        # The video src is not an asset reference for the name law: only the
        # poster file's own stem is. "Latency Cliff" echoes the mp4 stem but
        # not "thumb", so PA08 must stay silent.
        r = m.check_markup(
            '<video src="media/hooks/latency-cliff-hook.mp4" '
            'poster="media/thumb.webp" aria-label="Latency Cliff"></video>')
        assert codes(r) == []


class TestPA09DuplicateAcrossAssets:
    def test_same_alt_on_two_assets_warns_on_both(self):
        r = m.check_markup(img("a/x.png", CLEAN) + img("b/y.png", CLEAN))
        assert codes(r) == [m.PA_DUP_ACROSS, m.PA_DUP_ACROSS]
        assert r["errors"] == 0
        assert r["warnings"] == 2
        assert r["findings"][0]["element_index"] == 0
        assert r["findings"][1]["element_index"] == 1

    def test_same_alt_on_one_asset_twice_is_not_a_finding(self):
        r = m.check_markup(img("a/x.png", CLEAN) + img("a/x.png", CLEAN))
        assert r["ok"] is True

    def test_normalization_decides_equality(self):
        r = m.check_markup(img("a/x.png", "Latency cliff") +
                           img("b/y.png", "LATENCY--CLIFF"))
        assert codes(r) == [m.PA_DUP_ACROSS, m.PA_DUP_ACROSS]

    def test_blank_alts_are_not_compared(self):
        r = m.check_markup(img("a/x.png", "") + img("b/y.png", ""))
        assert m.PA_DUP_ACROSS not in codes(r)

    def test_decorative_elements_are_not_compared(self):
        r = m.check_markup(
            img("a/x.png", CLEAN, ' role="presentation"') +
            img("b/y.png", CLEAN))
        assert r["ok"] is True

    def test_message_names_the_other_assets(self):
        r = m.check_markup(img("a/x.png", CLEAN) + img("b/y.png", CLEAN))
        assert "b/y.png" in r["findings"][0]["message"]

    def test_poster_names_are_not_in_the_alt_population(self):
        r = m.check_markup(img("a/x.png", CLEAN) +
                           video("b/y.webp", CLEAN))
        assert m.PA_DUP_ACROSS not in codes(r)

    def test_spans_files_in_check_paths(self, tmp_path):
        (tmp_path / "one.html").write_text(img("a/x.png", CLEAN),
                                           encoding="utf-8")
        (tmp_path / "two.html").write_text(img("b/y.png", CLEAN),
                                           encoding="utf-8")
        r = m.check_paths([str(tmp_path / "one.html"),
                           str(tmp_path / "two.html")])
        assert codes(r) == [m.PA_DUP_ACROSS, m.PA_DUP_ACROSS]
        assert r["findings"][0]["source"].endswith("one.html")
        assert r["findings"][1]["source"].endswith("two.html")

    def test_per_file_audit_cannot_see_the_duplicate(self, tmp_path):
        (tmp_path / "one.html").write_text(img("a/x.png", CLEAN),
                                           encoding="utf-8")
        (tmp_path / "two.html").write_text(img("b/y.png", CLEAN),
                                           encoding="utf-8")
        assert m.check_path(str(tmp_path / "one.html"))["ok"] is True


class TestPA10DuplicateAttribute:
    def test_first_declaration_wins_and_the_second_is_reported(self):
        r = m.check_markup('<img src="a.png" alt="Latency cliff at p99" '
                           'alt="Poster frame for the video">')
        assert codes(r) == [m.PA_DUP_ATTR]
        assert r["records"][0]["text"] == "Latency cliff at p99"
        assert r["census"]["alt_duplicate_attribute"] == 1

    def test_duplicate_alt_on_a_missing_alt_element(self):
        r = m.check_markup('<img src="a.png" alt="" alt="">')
        assert codes(r) == [m.PA_BLANK, m.PA_DUP_ATTR]
        assert r["findings"][1]["src"] == "a.png"

    def test_duplicate_attribute_names_are_case_insensitive(self):
        r = m.check_markup('<img src="a.png" ALT="Latency cliff at p99" '
                           'alt="second description here">')
        assert codes(r) == [m.PA_DUP_ATTR]

    def test_duplicate_on_a_video_is_not_an_alt_finding(self):
        r = m.check_markup('<video poster="p.webp" aria-label="Latency cliff" '
                           'aria-label="other"></video>')
        assert m.PA_DUP_ATTR not in codes(r)


# ------------------------------------------------------------- exemptions
class TestDecorative:
    @pytest.mark.parametrize("extra", [
        ' role="presentation"', ' role="none"', ' aria-hidden="true"',
        ' ROLE="PRESENTATION"', ' aria-hidden="TRUE"',
    ])
    def test_decorative_exempts_every_law(self, extra):
        r = m.check_markup(img("media/kv_slo_latency_cliff_hook.webp", extra=extra)
                           + img("media/a.png", "Chart image", extra=extra)
                           + video("media/p.webp", extra=extra))
        assert r["ok"] is True
        assert r["census"]["decorative"] == 3
        assert all(rec["state"] == "decorative" for rec in r["records"])

    def test_decorative_element_that_still_carries_a_name_is_counted(self):
        # W129 A1 owns the "decorative but named" defect; census only here.
        r = m.check_markup(img("media/a.png", CLEAN, ' role="none"'))
        assert r["ok"] is True
        assert r["census"]["decorative_named"] == 1

    def test_aria_hidden_false_is_not_decorative(self):
        r = m.check_markup(img("media/a.png", extra=' aria-hidden="false"'))
        assert codes(r) == [m.PA_MISSING]

    def test_role_img_is_not_decorative(self):
        r = m.check_markup(img("media/a.png", extra=' role="img"'))
        assert codes(r) == [m.PA_MISSING]


class TestDataUri:
    def test_blank_alt_on_a_data_uri_is_counted_not_graded(self):
        r = m.check_markup(img("data:image/gif;base64,R0lGODlhAQ", ""))
        assert r["ok"] is True
        assert r["census"]["data_uri_blank"] == 1
        assert r["records"][0]["state"] == "data_uri_blank"

    def test_described_data_uri_is_graded_normally(self):
        r = m.check_markup(img("data:image/gif;base64,R0lGODlhAQ",
                              "Chart image"))
        assert codes(r) == [m.PA_BOILERPLATE]


# ------------------------------------------------------------ parser fidelity
class TestScanner:
    def test_script_bodies_are_not_dom(self):
        r = m.check_markup('<script>var s = \'<img src="x.png">\';</script>'
                           + img("y.png", CLEAN))
        assert r["census"]["elements"] == 1
        assert r["records"][0]["src"] == "y.png"

    def test_style_bodies_are_not_dom(self):
        r = m.check_markup('<style>/* <img src="x.png"> */</style>'
                           + img("y.png", CLEAN))
        assert r["census"]["elements"] == 1

    def test_blanking_preserves_line_numbers(self):
        markup = ('<script>\n\nvar a = 1;\n</script>\n'
                  + img("y.png", CLEAN))
        assert m.check_markup(markup)["records"][0]["line"] == 5

    def test_self_closing_tags_are_collected(self):
        assert m.scan_elements('<img src="a.png" />')[0]["tag"] == "img"

    def test_document_order_and_index(self):
        r = m.check_markup(img("a.png", CLEAN) + video("p.webp", CLEAN)
                           + img("b.png", CLEAN))
        assert [rec["index"] for rec in r["records"]] == [0, 1, 2]
        assert [rec["tag"] for rec in r["records"]] == ["img", "video", "img"]

    def test_valueless_attribute_is_blank_not_missing(self):
        r = m.check_markup("<img src=\"a.png\" alt>")
        assert codes(r) == [m.PA_BLANK]

    def test_entity_references_are_decoded(self):
        r = m.check_markup('<img src="a.png" alt="Latency &amp; cliff at p99">')
        assert r["records"][0]["text"] == "Latency & cliff at p99"

    def test_attribute_names_are_case_insensitive(self):
        r = m.check_markup('<IMG SRC="a.png" ALT="Chart image">')
        assert codes(r) == [m.PA_BOILERPLATE]

    def test_scan_elements_exposes_duplicates(self):
        el = m.scan_elements('<img src="a.png" alt="x" alt="y">')[0]
        assert el["duplicates"] == ["alt"]
        assert el["attrs"]["alt"] == "x"

    def test_other_tags_are_ignored(self):
        assert m.scan_elements('<picture><source srcset="a.webp">'
                               '<area alt="x"></picture>') == []


# ------------------------------------------------------------- report shape
class TestReportShape:
    def test_code_sets_are_disjoint_and_complete(self):
        assert set(m.ERROR_CODES) & set(m.WARNING_CODES) == set()
        assert set(m.LAWS) == set(m.ERROR_CODES) | set(m.WARNING_CODES)

    def test_every_finding_severity_matches_its_code(self):
        r = m.check_markup(
            img("media/a.png") + img("media/b.png", "Chart image")
            + img("media/c.png", "ROC curve")
            + video("media/p.webp"))
        assert {f["code"] for f in r["findings"]} == {
            m.PA_MISSING, m.PA_BOILERPLATE, m.PA_TERSE, m.PA_POSTER_NO_NAME}
        for f in r["findings"]:
            want = "error" if f["code"] in m.ERROR_CODES else "warning"
            assert f["severity"] == want

    def test_counts_match_findings(self):
        r = m.check_markup(img("media/a.png") + img("media/b.png", "ROC curve"))
        assert r["counts"] == {m.PA_MISSING: 1, m.PA_TERSE: 1}
        assert r["errors"] == 1
        assert r["warnings"] == 1
        assert r["ok"] is False

    def test_clean_markup_is_ok(self):
        r = m.check_markup(img("media/a.png", CLEAN) + video("p.webp", CLEAN))
        assert r["ok"] is True
        assert r["findings"] == []
        assert r["errors"] == 0 and r["warnings"] == 0

    def test_schema_and_source(self):
        r = m.check_markup(img("a.png", CLEAN), source="page.html")
        assert r["schema"] == m.SCHEMA == "l3-portfolio/mm2-poster-alt-lint/v1"
        assert r["source"] == "page.html"

    def test_findings_are_sorted_by_element_then_code(self):
        r = m.check_markup('<img src="a.png" alt="" alt="">'
                           + img("b.png"))
        assert [(f["element_index"], f["code"]) for f in r["findings"]] == \
            sorted((f["element_index"], f["code"]) for f in r["findings"])

    def test_report_is_json_serializable_and_deterministic(self):
        markup = (img("media/a.png") + img("media/b.png", "Chart image")
                  + img("media/kv_slo.webp", "Kv Slo")
                  + video("media/p.webp", "Poster frame for the video"))
        first = json.dumps(m.check_markup(markup), sort_keys=True)
        second = json.dumps(m.check_markup(markup), sort_keys=True)
        assert first == second
        assert json.loads(first)["schema"] == m.SCHEMA

    def test_census_sums(self):
        r = m.check_markup(
            img("media/a.png", CLEAN) + img("media/b.png")
            + img("media/c.png", "Chart image")
            + img("data:image/gif;base64,AA", "")
            + img("media/d.png", CLEAN, ' role="none"')
            + video("media/p.webp", CLEAN) + video("media/q.webp"))
        c = r["census"]
        assert c["elements"] == 7
        assert c["imgs"] == 5 and c["videos"] == 2
        assert c["videos_with_poster"] == 2
        # alt_present counts every non-decorative, non-blank alt, including
        # the boilerplate one that PA04 then fails.
        assert c["alt_present"] == 2
        assert c["alt_missing"] == 1
        assert c["data_uri_blank"] == 1
        assert c["decorative"] == 1
        assert c["names_present"] == 1 and c["names_missing"] == 1

    def test_record_carries_the_grading_evidence(self):
        r = m.check_markup(img("media/kv_slo_latency.webp",
                              "Latency cliff at p99"))
        rec = r["records"][0]
        assert rec["content_tokens"] == ["latency", "cliff", "p99"]
        assert rec["content_token_count"] == 3
        assert rec["stem_tokens"] == ["kv", "slo", "latency"]
        assert rec["min_content_tokens"] == 2


class TestBounds:
    @pytest.mark.parametrize("kwargs", [
        {"min_content_tokens": 0},
        {"min_content_tokens": -1},
        {"min_slug_overlap": 0},
        {"min_slug_overlap": -2},
    ])
    def test_out_of_range_bounds_raise(self, kwargs):
        with pytest.raises(ValueError):
            m.check_markup("<img src='a.png'>", **kwargs)

    @pytest.mark.parametrize("kwargs", [
        {"min_content_tokens": 0},
        {"min_slug_overlap": 0},
    ])
    def test_check_paths_validates_bounds_too(self, tmp_path, kwargs):
        with pytest.raises(ValueError):
            m.check_paths([str(tmp_path / "none.html")], **kwargs)

    def test_min_slug_overlap_reaches_the_grader(self):
        markup = img("media/cua-ruler-bench-hook.webp", "Cua Ruler")
        assert codes(m.check_markup(markup)) == [m.PA_SLUG_ECHO]
        # Raising the floor drops the echo; the two tokens then clear the
        # terse floor too, so the element is silent.
        assert m.check_markup(markup, min_slug_overlap=3)["ok"] is True


class TestFormatFindings:
    def test_one_line_per_finding_with_source_and_line(self):
        r = m.check_markup(img("a.png"), source="page.html")
        lines = m.format_findings(r)
        assert len(lines) == 1
        assert lines[0].startswith(f"page.html:1 {m.PA_MISSING} ")

    def test_empty_report_has_no_lines(self):
        assert m.format_findings(m.check_markup(img("a.png", CLEAN))) == []

    def test_finding_source_wins_over_report_source(self):
        r = m.check_markup(img("a.png"), source="report.html")
        r["findings"][0]["source"] = "file.html"
        assert m.format_findings(r)[0].startswith("file.html:1 ")


class TestEndToEnd:
    def test_check_path_reads_a_real_file(self, tmp_path):
        page = tmp_path / "page.html"
        page.write_text(
            "<!doctype html><html><body>\n"
            + img("media/charts/a.png", CLEAN) + "\n"
            + img("media/charts/b.png") + "\n"
            + "</body></html>\n", encoding="utf-8")
        r = m.check_path(str(page))
        assert r["source"] == str(page)
        assert codes(r) == [m.PA_MISSING]
        assert r["findings"][0]["line"] == 3

    def test_mixed_page_reports_every_law_once(self):
        markup = (
            img("media/a.png")
            + img("media/b.png", "")
            + img("media/kv_slo_latency_cliff_hook.webp",
                  "Latency Cliff Kv Slo Hook")
            + img("media/c.png", "Chart image")
            + img("media/d.png", "ROC curve")
            + video("media/p.webp")
            + video("media/q.webp", "Poster frame for the video")
            + video("media/hooks/cua-ruler-bench-hook-12s.webp",
                    "Cua Ruler Bench")
            + '<img src="media/e.png" alt="Latency cliff at p99" '
              'alt="dead markup">'
            + img("media/f.png", CLEAN) + img("media/g.png", CLEAN))
        r = m.check_markup(markup)
        assert set(codes(r)) == {
            m.PA_MISSING, m.PA_BLANK, m.PA_SLUG_ECHO, m.PA_BOILERPLATE,
            m.PA_TERSE, m.PA_POSTER_NO_NAME, m.PA_POSTER_BOILERPLATE,
            m.PA_POSTER_SLUG_ECHO, m.PA_DUP_ATTR, m.PA_DUP_ACROSS}
        assert r["census"]["elements"] == 11
        assert r["ok"] is False


class TestCli:
    def test_clean_file_returns_zero(self, tmp_path, capsys):
        page = tmp_path / "clean.html"
        page.write_text(img("a.png", CLEAN), encoding="utf-8")
        assert m.main([str(page)]) == 0
        assert "1 elements" in capsys.readouterr().out

    def test_failing_file_returns_one_and_prints_findings(self, tmp_path,
                                                          capsys):
        page = tmp_path / "bad.html"
        page.write_text(img("a.png"), encoding="utf-8")
        assert m.main([str(page)]) == 1
        out = capsys.readouterr().out
        assert m.PA_MISSING in out
        assert "1 errors, 0 warnings" in out

    def test_json_mode_emits_the_report(self, tmp_path, capsys):
        page = tmp_path / "bad.html"
        page.write_text(img("a.png"), encoding="utf-8")
        assert m.main([str(page), "--json"]) == 1
        assert json.loads(capsys.readouterr().out)["schema"] == m.SCHEMA

    def test_min_content_tokens_flag(self, tmp_path, capsys):
        page = tmp_path / "terse.html"
        page.write_text(img("a.png", "Latency cliff"), encoding="utf-8")
        assert m.main([str(page)]) == 0
        assert m.main([str(page), "--min-content-tokens", "3"]) == 1
        assert m.PA_TERSE in capsys.readouterr().out

    def test_no_paths_is_a_usage_error(self):
        with pytest.raises(SystemExit):
            m.main([])
