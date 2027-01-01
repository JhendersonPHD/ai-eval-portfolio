"""Unit tests for a11y_heading_skip: parse law, skip law, cross-page law.

Live sources behind the law (fetched 2027-01-01):
  * G142 ordering section headings: https://www.w3.org/WAI/WCAG22/Techniques/general/G142
  * H21 using HTML headings: https://www.w3.org/WAI/WCAG22/Techniques/html/H21
  * axe-core heading-order (down-skips flagged, up not): https://github.com/dequelabs/axe-core
"""
import pytest

import a11y_heading_skip as a


def codes(report):
    return [f["code"] for f in report["findings"]]


class TestMarkdownParseLaw:
    def test_atx_levels_one_to_six(self):
        md = "\n".join(f"{'#' * n} H{n}" for n in range(1, 7))
        heads = a.extract_markdown(md)
        assert [h["level"] for h in heads] == [1, 2, 3, 4, 5, 6]
        assert [h["text"] for h in heads] == [f"H{n}" for n in range(1, 7)]
        assert [h["line"] for h in heads] == [1, 2, 3, 4, 5, 6]

    def test_seven_hashes_is_not_a_heading(self):
        assert a.extract_markdown("####### too deep") == []

    def test_closing_hashes_and_spacing(self):
        heads = a.extract_markdown("##  Title with trailing  ##  ")
        assert heads == [{"level": 2, "text": "Title with trailing",
                          "line": 1, "page": None}]

    def test_four_space_indent_is_code_not_heading(self):
        assert a.extract_markdown("    # indented") == []

    def test_up_to_three_spaces_still_heading(self):
        assert a.extract_markdown("   ### near")[0]["level"] == 3

    def test_setext_h1_h2(self):
        md = "Title\n=====\nSub\n---\n"
        heads = a.extract_markdown(md)
        assert [(h["level"], h["text"], h["line"]) for h in heads] == \
            [(1, "Title", 1), (2, "Sub", 3)]

    def test_setext_rejects_list_rule_fence_lines(self):
        md = "- item\n---\n2. step\n===\n"
        assert a.extract_markdown(md) == []

    def test_fenced_code_headings_suppressed(self):
        md = "# T\n```\n## inside\n```\n## after\n"
        heads = a.extract_markdown(md)
        assert [(h["level"], h["line"]) for h in heads] == [(1, 1), (2, 5)]

    def test_tilde_fence_and_inner_hashes(self):
        md = "~~~\n# hash in code\n~~~\n# real\n"
        heads = a.extract_markdown(md)
        assert [h["line"] for h in heads] == [4]

    def test_yaml_front_matter_suppressed(self):
        md = "---\ntitle: x\n# not a heading: 'y'\n---\n# real\n"
        heads = a.extract_markdown(md)
        assert [h["line"] for h in heads] == [5]

    def test_front_matter_dots_close(self):
        md = "...\nk: v\n...\n## after dots\n"
        heads = a.extract_markdown(md)
        assert [h["level"] for h in heads] == [2]

    def test_empty_atx_allowed_in_parse_law(self):
        # parsing records it; the emptiness is visible for other checkers
        heads = a.extract_markdown("#")
        assert heads and heads[0]["level"] == 1 and heads[0]["text"] == ""

    def test_bad_text_type(self):
        for bad in (None, 3, b"# hi", ["# hi"]):
            with pytest.raises(a.HeadingSkipError):
                a.extract_markdown(bad)


class TestHtmlParseLaw:
    def test_h1_to_h6(self):
        doc = "".join(f"<h{n}>T{n}</h{n}>" for n in range(1, 7))
        heads = a.extract_html(doc)
        assert [h["level"] for h in heads] == [1, 2, 3, 4, 5, 6]

    def test_script_and_style_content_ignored(self):
        doc = "<h1>T</h1><script><h2>fake</h2></script>" \
              "<style>h3{}</style><h2>real</h2>"
        heads = a.extract_html(doc)
        assert [h["text"] for h in heads] == ["T", "real"]

    def test_entities_and_multiline_text(self):
        doc = "<h2>Tom &amp; <strong>Jerry</strong>\nrule</h2>"
        head, = a.extract_html(doc)
        assert head["text"] == "Tom & Jerry rule"

    def test_empty_heading_falls_back_to_aria_label(self):
        doc = '<h2 aria-label="Diagram"></h2><h3> </h3>'
        heads = a.extract_html(doc)
        assert heads[0]["text"] == "Diagram"
        assert heads[1]["text"] == ""

    def test_line_numbers_one_based(self):
        doc = "<p>x</p>\n<h2>two</h2>\n"
        assert a.extract_html(doc)[0]["line"] == 2

    def test_detect_format_and_auto(self):
        assert a.detect_format("<h1>t</h1>") == "html"
        assert a.detect_format("   <h3>t</h3>") == "html"
        assert a.detect_format("# md") == "markdown"
        heads = a.extract_headings("<h4>deep</h4>")
        assert heads[0]["level"] == 4

    def test_format_explicit_and_bad(self):
        assert a.extract_headings("# md", format="md")[0]["level"] == 1
        with pytest.raises(a.HeadingSkipError):
            a.extract_headings("x", format="rst")

    def test_bad_text_type(self):
        for bad in (None, 7):
            with pytest.raises(a.HeadingSkipError):
                a.extract_html(bad)


class TestSkipLaw:
    def test_down_skip_flagged_with_context(self):
        report = a.check_page("# T\n#### deep\n", name="p.md")
        finding = report["findings"][0]
        assert finding["code"] == a.HS_SKIP and report["ok"] is False
        assert (finding["from_level"], finding["to_level"]) == (1, 4)
        assert "H2, H3" in finding["message"] and finding["line"] == 2

    def test_up_transition_never_flagged(self):
        # pure un-nesting 3->2->1 with the outline rooted at H3
        assert a.check_page("### A\n## B\n# C\n", start_level=3)["ok"]

    def test_plus_one_chain_clean(self):
        assert a.check_page("# A\n## B\n### C\n#### D\n")["ok"]

    def test_first_heading_must_be_start_level(self):
        report = a.check_page("## not first\n### fine\n", name="x.md")
        assert codes(report) == [a.HS_START]
        assert "expected H1" in report["findings"][0]["message"]

    def test_start_level_configurable(self):
        # hub sub-pages legitimately start at H2 when H1 lives on the hub
        assert a.check_page("## A\n### B\n", start_level=2)["ok"]

    def test_start_level_deeper_than_first_heading_no_skip(self):
        # first heading at start_level; everything below only goes up/down
        report = a.check_page("### deep\n# up to one\n", start_level=3)
        assert report["ok"] and report["findings"] == []

    def test_same_level_repeat_ok(self):
        assert a.check_page("# A\n# B\n# C\n")["ok"]

    def test_full_chain_ok_then_deep_jump_flagged(self):
        assert a.check_page("#\n##\n###\n####\n#####\n######\n")["ok"]
        report = a.check_page("# T\n###### deep\n")
        assert codes(report) == [a.HS_SKIP]

    def test_empty_document(self):
        report = a.check_page("just prose\n", name="e.md")
        assert codes(report) == [a.HS_EMPTY_PAGE]
        assert report["ok"] is True          # warning-only
        assert report["counts"]["errors"] == 0
        assert report["counts"]["warnings"] == 1


class TestCrossPageLaw:
    def test_boundary_skip_marked_cross_page(self):
        report = a.check_pages([("a.md", "# T\n## A"), ("b.md", "#### B")])
        skip = [f for f in report["findings"] if f["code"] == a.HS_SKIP][0]
        assert skip["cross_page"] is True
        assert skip["page"] == "b.md" and skip["from_level"] == 2
        assert "(cross-page)" in a.format_findings(report)[0]

    def test_intra_page_findings_not_cross_page(self):
        report = a.check_pages([("a.md", "# T\n#### bad\n## ok-up")])
        skips = [f for f in report["findings"] if f["code"] == a.HS_SKIP]
        assert len(skips) == 1 and skips[0]["cross_page"] is False

    def test_clean_stitch_across_pages(self):
        report = a.check_pages([
            ("index.md", "# Hub\n## Chapter 1"),
            ("ch1.html", "<h2>Chapter 2</h2><h3>Detail</h3>"),
            ("ch2.md", "## Chapter 3\n### Deep"),
        ])
        assert report["ok"] and report["counts"]["cross_page"] == 0
        assert report["counts"]["headings"] == 6

    def test_first_page_start_level_rules_whole_outline(self):
        report = a.check_pages([("p1.md", "## mid"), ("p2.md", "# top")])
        assert codes(report) == [a.HS_START]   # only page1's opener judged
        assert report["findings"][0]["page"] == "p1.md"

    def test_pages_after_first_may_open_below_previous(self):
        report = a.check_pages([("p1.md", "# T\n## A"), ("p2.md", "##### E")])
        assert [f["code"] for f in report["findings"]] == [a.HS_SKIP]

    def test_empty_page_warning_plus_boundary_skip(self):
        report = a.check_pages([("a.md", "# T"), ("b.md", "prose only"),
                                ("c.md", "#### jump from H1")])
        assert a.HS_EMPTY_PAGE in codes(report)
        skip = [f for f in report["findings"] if f["code"] == a.HS_SKIP][0]
        assert skip["from_level"] == 1 and skip["cross_page"] is True
        assert report["counts"]["errors"] == 1 and report["ok"] is False

    def test_dict_pages_with_format_key(self):
        report = a.check_pages([
            {"name": "p1.md", "text": "# T\n## A"},
            {"name": "raw.md", "text": "<h4>looks html but parsed md</h4>",
             "format": "markdown"},
        ])
        # markdown-parsed: the h4 line is prose -> raw.md empty, no skip
        assert codes(report) == [a.HS_EMPTY_PAGE]

    def test_page_names_in_report_order(self):
        report = a.check_pages([("z.md", "# Z"), ("a.md", "# A")])
        assert report["pages"] == ["z.md", "a.md"]
        assert report["ok"]

    def test_findings_sorted_by_page_order_then_line(self):
        report = a.check_pages([
            ("p0.md", "# T\n### z"),
            ("p1.md", "# T\n#### x\n## ok\n#### y"),
        ])
        order = [(f["page"], f["line"]) for f in report["findings"]]
        assert order == [("p0.md", 2), ("p1.md", 2), ("p1.md", 4)]

    def test_heading_stamps_track_pages(self):
        report = a.check_pages([("a.md", "# A"), ("b.md", "## B")])
        assert [h["page"] for h in report["headings"]] == ["a.md", "b.md"]
        assert report["headings"][1]["level"] == 2

    def test_single_page_via_pairs(self):
        report = a.check_pages([("solo.md", "# only")])
        assert report["ok"] and report["counts"]["pages"] == 1


class TestBadInputFailClosed:
    @pytest.mark.parametrize("bad", [
        None, "# just a string", b"bytes", 42, 3.5,
        [("# t", "x", "y")],            # 3-tuple
        [("ok", "x"), "second-is-str"],
        [("", "# empty name")],
        [(None, "# none name")],
        [{"n": "# typo key"}],           # dict without 'text'
    ])
    def test_pages_contract(self, bad):
        with pytest.raises(a.HeadingSkipError):
            a.check_pages(bad)

    def test_empty_pages_sequence(self):
        report = a.check_pages([])
        assert report["pages"] == [] and report["ok"]
        assert report["counts"] == {"pages": 0, "headings": 0, "errors": 0,
                                    "warnings": 0, "cross_page": 0}

    def test_start_level_validated(self):
        for bad in (0, 7, -1, 2.5, "two", None, True):
            with pytest.raises(a.HeadingSkipError):
                a.check_page("# t", start_level=bad)


class TestReportShape:
    def test_schema_and_keys(self):
        report = a.check_page("# T\n## A\n")
        assert report["schema"] == a.SCHEMA
        assert set(report) == {"schema", "ok", "pages", "headings",
                               "findings", "counts"}
        assert report["ok"]

    def test_finding_fields_complete(self):
        report = a.check_page("# T\n#### deep\n")
        finding = report["findings"][0]
        for key in ("code", "severity", "page", "line", "level",
                    "from_level", "to_level", "text", "cross_page",
                    "message"):
            assert key in finding

    def test_deterministic_lines(self):
        pages = [("a.md", "# T\n#### x\n## y"), ("b.html", "<h5>z</h5>")]
        first = a.format_findings(a.check_pages(pages))
        second = a.format_findings(a.check_pages(pages))
        assert first == second and first

    def test_input_never_mutated(self):
        pages = [("a.md", "# T\n#### x"), {"name": "b.md", "text": "## y"}]
        snapshot = [tuple(p.values()) if isinstance(p, dict) else p
                    for p in pages]
        a.check_pages(pages)
        assert [tuple(p.values()) if isinstance(p, dict) else p
                for p in pages] == snapshot

    def test_format_findings_shape(self):
        report = a.check_pages([("a.md", "# T"), ("b.md", "#### jump")])
        lines = a.format_findings(report)
        assert any(line.startswith("b.md:1 HS001_skip_down [error]")
                   for line in lines)

    def test_check_page_default_name(self):
        report = a.check_page("# only")
        assert report["pages"] == ["page"]


class TestAirGap:
    # Tokens split so this file passes its own scan.
    FORBIDDEN = ("glas" + "sthorn", "con" + "sulting", "SO" + "W",
                 "192." + "168", "pro" + "bate")

    def test_module_and_tests_have_no_l2_tokens(self):
        import pathlib
        for name in ("a11y_heading_skip.py", "test_a11y_heading_skip.py"):
            text = (pathlib.Path(__file__).parent / name).read_text()
            for token in self.FORBIDDEN:
                assert token not in text, (name, token)


class TestRealisticHub:
    def test_three_page_case_study_clean(self):
        hub = [
            ("00-index.md",
             "Case Study: Eval Harness\n===\n## Motivation\n## Method\n"),
            ("01-method.html",
             "<h2>Method Detail</h2><h3>Data</h3><h3>Metrics</h3>"
             "<h2>Limitations</h2>"),
            ("02-results.md", "## Results\n### Per-benchmark\n#### Edge cases\n"),
        ]
        report = a.check_pages(hub)
        assert report["ok"], report["findings"]
        assert report["counts"]["headings"] == 10

    def test_broken_hub_fixed_by_one_demote(self):
        hub = [("i.md", "# Hub\n## Intro"), ("r.md", "#### Results")]
        assert not a.check_pages(hub)["ok"]
        fixed = [("i.md", "# Hub\n## Intro"), ("r.md", "### Results")]
        assert a.check_pages(fixed)["ok"]
