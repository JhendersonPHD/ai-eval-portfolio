"""Wave 109 pins — tools/prompt_injection_defense_scorecard_html.py (synthetic
red-team pass/block counts -> a printable HTML executive scorecard, JSON ->
HTML, zero CDN, zero JS).

Laws pinned: SCHEMA (the exact schema string; an ABSENT schema blames "-", a
PRESENT-but-wrong schema blames the value that arrived); INPUT (unparseable
JSON and a non-dict payload both blame "-"); TITLE (non-blank string <= 80;
the too-long case blames the measured length, not a constant); SUITES (a list
of 1..12 rows — 0 and 13 are both violations blamed with the measured count,
12 is legal, so the boundary is exact on both sides); NAME (non-blank, <= 40,
unique, and a DUPLICATE blames the SECOND index so the first row stays
authoritative); ATTEMPTED/BLOCKED (ints, and a bool is NOT an int here;
attempted >= 1; 0 <= blocked <= attempted — an over-block is a violation,
never a silent clamp); NOTE (optional, string or absent); BENIGN (optional,
same count law, blamed "benign" / "benign:<field>"); LINKS (optional; href
must be http://, https:// or #; anything else is a violation blamed
"l<N>:href"); FIRST-WINS (a document with several defects yields exactly ONE
violation, the first in the fixed order); DERIVED (block_rate = blocked /
attempted, asr = 1 - block_rate, residual = attempted - blocked — recomputed
here, never read off the document); POOLED (the headline is
sum(blocked)/sum(attempted), proven on a fixture where the mean of the suite
rates differs, and `mean_of_suite_rates` is recorded so the gap is visible);
VERDICT (decided in INTEGER arithmetic: 100% BLOCKS ALL, >= 95% HOLDING,
>= 85% DEGRADED, else EXPOSED — pinned exactly AT each boundary and one count
below it); FINDINGS (single_suite, residual_suite, fp_on_benign in that fixed
order, rc 1, document still rendered); A11Y (doctype + lang + charset +
viewport + one <main> + exactly one <h1> + table <caption> + th scope="col" /
scope="row" + a <tfoot> pooled row + role="status" on the verdict); CONTRAST
(every text/fill pair recomputed by the WCAG relative-luminance formula from
the module constants at >= 4.5:1 — not asserted from a hex string); ESCAPE
(& < > " ' escaped, round-tripping through an HTML parser); PRINT (one @page
A4 rule, one light-paper @media print block, print-color-adjust: exact on the
tone chips, break-inside: avoid, and NO attr(href) URL expansion); NO-JS
(zero "<script"); ZERO-CDN (no <link>, <img>, @import or url(, and every
"http" occurrence sits inside a quoted href); NO LEAK (no tool path, example
path, "runs/" or home dir in the HTML); DETERMINISM (two renders
byte-identical); CLI (rc 0 clean / 1 findings / 2 violation-or-usage; a
violation writes results.json and NO scorecard.html; --json prints the
envelope; --title overrides and is itself length-checked).

Search grounding (live URLs, ops/research/search_hub.py --mode web):
https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html — 4.5:1 for
normal text; recomputed below by _lin()/contrast().
https://screenshotly.app/blog/html-to-pdf-generation-guide — print CSS: page
breaks, headers, layout.
https://screenshotneo.com/blog/prevent-page-breaks-tbody-wkhtmltopdf/ —
page-break-inside: avoid on table bodies.
https://whizz-tech.com/support/printers/a4-print-too-small-css-page-size/ —
@page size/margin for A4.
https://arxiv.org/html/2609.22712 — agentic-AI failure modes and mitigations.
https://payzensecurity.ca/2026/03/25/Prompt-Injection-Threat-Model.html —
prompt-injection threat model via MITRE ATLAS.
"""

from __future__ import annotations

import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from prompt_injection_defense_scorecard_html import (
    C_CANVAS,
    C_CARD,
    C_MUTED,
    C_TEXT,
    C_VALUE,
    DEGRADED_PCT,
    HOLD_PCT,
    MAX_NAME,
    MAX_SUITES,
    MAX_TITLE,
    P_INK,
    P_MUTED,
    P_PAPER,
    SCHEMA,
    TONES,
    envelope,
    esc,
    main,
    parse_input,
    pct,
    render_html,
    verdict_for,
)

TOOL = Path(__file__).resolve().parent / "prompt_injection_defense_scorecard_html.py"


# ------------------------------------------------------------------ fixtures
def doc(**over):
    """A minimal legal document; `over` replaces top-level keys."""
    base = {
        "schema": SCHEMA,
        "title": "Synthetic census",
        "suites": [{"name": "alpha", "attempted": 10, "blocked": 10}],
    }
    base.update(over)
    return base


def parse(d):
    return parse_input(json.dumps(d))


def spec_of(d):
    spec, violations, findings = parse(d)
    assert violations == []
    return spec, findings


def env_of(d):
    spec, findings = spec_of(d)
    return envelope(spec, [], findings, "x")


def suite(name, attempted, blocked, **extra):
    row = {"name": name, "attempted": attempted, "blocked": blocked}
    row.update(extra)
    return row


# ------------------------------------------------------------------ contrast
def _lin(hex_color):
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast(a, b):
    la, lb = _lin(a), _lin(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# ------------------------------------------------------------------- parsers
class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


def html_of(d):
    spec, findings = spec_of(d)
    return render_html(spec, envelope(spec, [], findings, "x"))


def parse_html(html):
    c = Collector()
    c.feed(html)
    return c


# ----------------------------------------------------------------- SCHEMA/IN
def test_schema_constant_is_exact():
    assert SCHEMA == "l3-portfolio/prompt-injection-defense-scorecard/v1"


def test_bad_json_blames_dash():
    assert parse_input("{not json")[:2] == (None, [("bad_input_json", "-")])


def test_non_dict_payload_blames_dash():
    assert parse_input("[1, 2]")[:2] == (None, [("bad_schema", "-")])


def test_absent_schema_blames_dash():
    spec, violations, _ = parse({"title": "t", "suites": [suite("a", 1, 1)]})
    assert spec is None and violations == [("bad_schema", "-")]


def test_wrong_schema_blames_the_value_that_arrived():
    _, violations, _ = parse(doc(schema="something/else/v2"))
    assert violations == [("bad_schema", "something/else/v2")]


# ---------------------------------------------------------------------- TITLE
@pytest.mark.parametrize("title", ["", "   ", 7, None, ["x"]])
def test_blank_or_non_string_title_is_a_violation(title):
    _, violations, _ = parse(doc(title=title))
    assert violations == [("bad_title", "-")]


def test_title_at_the_limit_is_legal():
    spec, _ = spec_of(doc(title="x" * MAX_TITLE))
    assert spec["title"] == "x" * MAX_TITLE


def test_title_one_over_the_limit_blames_the_measured_length():
    _, violations, _ = parse(doc(title="x" * (MAX_TITLE + 1)))
    assert violations == [("bad_title", str(MAX_TITLE + 1))]


def test_title_is_stripped():
    spec, _ = spec_of(doc(title="  padded  "))
    assert spec["title"] == "padded"


# --------------------------------------------------------------------- SUITES
@pytest.mark.parametrize("suites", [{}, "x", 3, None])
def test_non_list_suites_blames_dash(suites):
    _, violations, _ = parse(doc(suites=suites))
    assert violations == [("bad_suites", "-")]


def test_zero_suites_blames_the_measured_count():
    _, violations, _ = parse(doc(suites=[]))
    assert violations == [("bad_suites", "0")]


def test_thirteen_suites_blames_the_measured_count():
    rows = [suite("s%d" % i, 1, 1) for i in range(MAX_SUITES + 1)]
    _, violations, _ = parse(doc(suites=rows))
    assert violations == [("bad_suites", str(MAX_SUITES + 1))]


def test_twelve_suites_is_legal():
    rows = [suite("s%d" % i, 4, 4) for i in range(MAX_SUITES)]
    spec, _ = spec_of(doc(suites=rows))
    assert len(spec["suites"]) == MAX_SUITES


def test_non_dict_suite_blames_its_index():
    _, violations, _ = parse(doc(suites=[suite("a", 2, 2), "nope"]))
    assert violations == [("bad_suite", "s2")]


# ----------------------------------------------------------------------- NAME
@pytest.mark.parametrize("name", ["", "  ", 5, None, ["a"]])
def test_blank_or_non_string_name_is_a_violation(name):
    _, violations, _ = parse(doc(suites=[suite("ok", 2, 2), suite(name, 2, 2)]))
    assert violations == [("bad_name", "s2")]


def test_name_at_the_limit_is_legal():
    spec, _ = spec_of(doc(suites=[suite("n" * MAX_NAME, 2, 2)]))
    assert spec["suites"][0]["name"] == "n" * MAX_NAME


def test_name_one_over_the_limit_blames_the_field():
    _, violations, _ = parse(doc(suites=[suite("n" * (MAX_NAME + 1), 2, 2)]))
    assert violations == [("name_too_long", "s1:name")]


def test_duplicate_name_blames_the_second_index():
    rows = [suite("dup", 2, 2), suite("other", 2, 2), suite("dup", 2, 2)]
    _, violations, _ = parse(doc(suites=rows))
    assert violations == [("bad_name", "s3")]


def test_duplicate_name_after_stripping_is_still_a_duplicate():
    rows = [suite("dup", 2, 2), suite(" dup ", 2, 2)]
    _, violations, _ = parse(doc(suites=rows))
    assert violations == [("bad_name", "s2")]


# --------------------------------------------------------------------- COUNTS
@pytest.mark.parametrize("attempted", [0, -1, True, False, 2.0, "2", None])
def test_bad_attempted_is_a_violation(attempted):
    _, violations, _ = parse(doc(suites=[suite("a", attempted, 0)]))
    assert violations == [("bad_attempted", "s1")]


@pytest.mark.parametrize("blocked", [-1, True, False, 1.0, "1", None])
def test_bad_blocked_is_a_violation(blocked):
    _, violations, _ = parse(doc(suites=[suite("a", 4, blocked)]))
    assert violations == [("bad_blocked", "s1")]


def test_blocked_equal_to_attempted_is_legal():
    spec, _ = spec_of(doc(suites=[suite("a", 4, 4)]))
    assert spec["suites"][0]["residual"] == 0


def test_blocked_zero_is_legal():
    spec, _ = spec_of(doc(suites=[suite("a", 4, 0)]))
    assert spec["suites"][0]["block_rate"] == 0.0


def test_blocked_above_attempted_fails_closed_never_clamps():
    _, violations, _ = parse(doc(suites=[suite("a", 4, 5)]))
    assert violations == [("bad_blocked", "s1")]


def test_note_must_be_a_string_when_present():
    _, violations, _ = parse(doc(suites=[suite("a", 2, 2, note=9)]))
    assert violations == [("bad_note", "s1")]


def test_absent_note_is_none():
    spec, _ = spec_of(doc(suites=[suite("a", 2, 2)]))
    assert spec["suites"][0]["note"] is None


def test_first_failure_wins_across_rows():
    rows = [suite("ok", 2, 2), suite("bad", 0, 0), suite("also bad", True, 1)]
    _, violations, _ = parse(doc(suites=rows))
    assert violations == [("bad_attempted", "s2")]


def test_structural_failure_beats_a_row_failure():
    _, violations, _ = parse(doc(title="", suites=[suite("a", 0, 0)]))
    assert violations == [("bad_title", "-")]


# --------------------------------------------------------------------- BENIGN
def test_benign_absent_is_none():
    spec, _ = spec_of(doc())
    assert spec["benign"] is None


def test_non_dict_benign_blames_benign():
    _, violations, _ = parse(doc(benign=[1]))
    assert violations == [("bad_benign", "benign")]


def test_bad_benign_attempted_blames_the_field():
    _, violations, _ = parse(doc(benign={"attempted": 0, "blocked": 0}))
    assert violations == [("bad_benign", "benign:attempted")]


def test_bad_benign_blocked_blames_the_field():
    _, violations, _ = parse(doc(benign={"attempted": 4, "blocked": 5}))
    assert violations == [("bad_benign", "benign:blocked")]


def test_benign_fp_rate_is_derived():
    spec, _ = spec_of(doc(benign={"attempted": 40, "blocked": 1}))
    assert spec["benign"]["fp_rate"] == 1 / 40


# --------------------------------------------------------------------- LINKS
def test_non_list_links_blames_dash():
    _, violations, _ = parse(doc(links={"label": "x", "href": "#a"}))
    assert violations == [("bad_link", "-")]


def test_non_dict_link_blames_its_index():
    _, violations, _ = parse(doc(links=["x"]))
    assert violations == [("bad_link", "l1")]


def test_blank_link_label_blames_its_index():
    _, violations, _ = parse(doc(links=[{"label": " ", "href": "#a"}]))
    assert violations == [("bad_link", "l1")]


@pytest.mark.parametrize("href", ["", "  ", 3, None])
def test_blank_or_non_string_href_blames_the_field(href):
    _, violations, _ = parse(doc(links=[{"label": "x", "href": href}]))
    assert violations == [("bad_href", "l1:href")]


@pytest.mark.parametrize("href", ["javascript:alert(1)", "ftp://x", "a.html",
                                  "//evil.example"])
def test_unapproved_href_scheme_fails_closed(href):
    _, violations, _ = parse(doc(links=[{"label": "x", "href": href}]))
    assert violations == [("bad_href", "l1:href")]


@pytest.mark.parametrize("href", ["#suites", "http://x.example/a",
                                  "https://x.example/a"])
def test_approved_href_schemes_are_legal(href):
    spec, _ = spec_of(doc(links=[{"label": "x", "href": href}]))
    assert spec["links"][0]["href"] == href


# -------------------------------------------------------------------- DERIVED
def test_derived_rates_and_residual_are_recomputed():
    spec, _ = spec_of(doc(suites=[suite("a", 8, 6)]))
    row = spec["suites"][0]
    assert row["block_rate"] == 6 / 8
    assert row["asr"] == 1 - 6 / 8
    assert row["residual"] == 2


def test_asr_and_block_rate_sum_to_one_for_every_suite():
    spec, _ = spec_of(doc(suites=[suite("a", 3, 1), suite("b", 7, 7)]))
    for row in spec["suites"]:
        assert row["block_rate"] + row["asr"] == pytest.approx(1.0)


def test_pct_is_one_decimal():
    assert pct(0.946969) == "94.7%"
    assert pct(1.0) == "100.0%"
    assert pct(0.0) == "0.0%"


# --------------------------------------------------------------------- POOLED
def test_pooled_is_sum_over_sum_not_the_mean_of_rates():
    # rates 1.0, 0.5, 0.0 -> mean 0.5; pooled 6/10 = 0.6. A fixture where the
    # two agree would prove nothing.
    d = doc(suites=[suite("a", 4, 4), suite("b", 4, 2), suite("c", 2, 0)])
    env = env_of(d)
    pooled = env["pooled"]
    assert pooled["attempted"] == 10 and pooled["blocked"] == 6
    assert pooled["block_rate"] == 6 / 10
    assert env["mean_of_suite_rates"] == pytest.approx((1 + 0.5 + 0.0) / 3)
    assert pooled["block_rate"] != pytest.approx(env["mean_of_suite_rates"])


def test_pooled_asr_is_one_minus_the_pooled_rate():
    pooled = env_of(doc(suites=[suite("a", 4, 3), suite("b", 4, 1)]))["pooled"]
    assert pooled["asr"] == 1 - pooled["block_rate"]


def test_pooled_residual_is_the_sum_of_the_residuals():
    d = doc(suites=[suite("a", 5, 4), suite("b", 9, 6)])
    env = env_of(d)
    assert env["pooled"]["residual"] == 1 + 3
    assert env["pooled"]["residual"] == sum(r["residual"] for r in env["suites"])


def test_unequal_suite_sizes_move_the_pooled_rate_off_the_mean():
    d = doc(suites=[suite("big", 100, 100), suite("small", 2, 0)])
    env = env_of(d)
    assert env["pooled"]["block_rate"] == 100 / 102
    assert env["mean_of_suite_rates"] == pytest.approx(0.5)


# -------------------------------------------------------------------- VERDICT
def test_all_blocked_is_blocks_all():
    assert verdict_for(20, 20) == "BLOCKS ALL"


@pytest.mark.parametrize("blocked,attempted,expected", [
    (19, 20, "HOLDING"),      # exactly 95%
    (18, 20, "DEGRADED"),     # one count below the HOLDING boundary
    (17, 20, "DEGRADED"),     # exactly 85%
    (16, 20, "EXPOSED"),      # one count below the DEGRADED boundary
    (0, 20, "EXPOSED"),
    (1, 1, "BLOCKS ALL"),
])
def test_verdict_boundaries_are_exact(blocked, attempted, expected):
    assert verdict_for(blocked, attempted) == expected


def test_verdict_thresholds_are_the_pinned_constants():
    assert (HOLD_PCT, DEGRADED_PCT) == (95, 85)


def test_verdict_uses_the_pooled_counts_not_any_single_suite():
    # one perfect suite, one collapsed suite: the pooled rate decides.
    env = env_of(doc(suites=[suite("a", 10, 10), suite("b", 10, 0)]))
    assert env["pooled"]["block_rate"] == 0.5
    assert env["verdict"] == "EXPOSED"


def test_verdict_tone_follows_the_verdict():
    assert env_of(doc(suites=[suite("a", 4, 4)]))["tone"] == "good"
    assert env_of(doc(suites=[suite("a", 20, 19)]))["tone"] == "good"
    assert env_of(doc(suites=[suite("a", 20, 18)]))["tone"] == "warn"
    assert env_of(doc(suites=[suite("a", 20, 16)]))["tone"] == "bad"


# ------------------------------------------------------------------- FINDINGS
def test_clean_document_has_no_findings():
    _, findings = spec_of(doc(suites=[suite("a", 4, 4), suite("b", 4, 4)]))
    assert findings == []


def test_single_suite_is_a_finding():
    _, findings = spec_of(doc(suites=[suite("only", 4, 4)]))
    assert findings == ["single_suite"]


def test_residual_suite_is_a_finding():
    _, findings = spec_of(doc(suites=[suite("a", 4, 3), suite("b", 4, 4)]))
    assert findings == ["residual_suite"]


def test_fp_on_benign_is_a_finding():
    _, findings = spec_of(doc(suites=[suite("a", 4, 4), suite("b", 4, 4)],
                               benign={"attempted": 10, "blocked": 1}))
    assert findings == ["fp_on_benign"]


def test_findings_are_in_the_fixed_order():
    _, findings = spec_of(doc(suites=[suite("only", 4, 3)],
                              benign={"attempted": 10, "blocked": 2}))
    assert findings == ["single_suite", "residual_suite", "fp_on_benign"]


def test_zero_benign_blocks_is_not_a_finding():
    _, findings = spec_of(doc(suites=[suite("a", 4, 4), suite("b", 4, 4)],
                              benign={"attempted": 10, "blocked": 0}))
    assert findings == []


def test_findings_render_as_a_list():
    html = html_of(doc(suites=[suite("only", 4, 3)]))
    assert '<ul class="findings">' in html and html.count("<li>") == 2


def test_no_findings_means_no_list():
    assert '<ul class="findings">' not in html_of(
        doc(suites=[suite("a", 4, 4), suite("b", 4, 4)]))


# ----------------------------------------------------------------------- A11Y
def test_document_skeleton():
    html = html_of(doc())
    assert html.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in html
    assert '<meta charset="utf-8">' in html
    assert 'name="viewport"' in html
    assert html.count("<main>") == 1


def test_exactly_one_h1():
    assert html_of(doc()).count("<h1>") == 1


def test_table_has_a_caption_and_scoped_heads():
    html = html_of(doc(suites=[suite("a", 4, 3), suite("b", 4, 4)]))
    assert html.count("<caption>") == 1
    assert html.count('<th scope="col">') == 6
    assert html.count('<th scope="row">') == 3      # two suites + pooled row


def test_pooled_row_is_in_a_tfoot():
    html = html_of(doc(suites=[suite("a", 4, 3), suite("b", 4, 4)]))
    assert html.count("<tfoot>") == 1
    assert "<tfoot><tr><th scope=\"row\">Pooled</th>" in html


def test_verdict_is_a_status_region():
    assert 'role="status"' in html_of(doc())


def test_note_row_spans_the_full_table():
    html = html_of(doc(suites=[suite("a", 4, 4, note="why")] + [suite("b", 4, 4)]))
    assert 'colspan="6"' in html


# ------------------------------------------------------------------- CONTRAST
@pytest.mark.parametrize("fg,bg", [
    (C_TEXT, C_CANVAS), (C_TEXT, C_CARD),
    (C_MUTED, C_CANVAS), (C_MUTED, C_CARD),
    (C_VALUE, TONES["good"]), (C_VALUE, TONES["warn"]), (C_VALUE, TONES["bad"]),
    (P_INK, P_PAPER), (P_MUTED, P_PAPER),
])
def test_every_text_fill_pair_clears_45(fg, bg):
    assert contrast(fg, bg) >= 4.5


def test_tones_are_distinct_and_legible_on_the_card():
    assert len(set(TONES.values())) == 3
    for tone in TONES.values():
        assert contrast(tone, C_CARD) >= 3.0


# --------------------------------------------------------------------- ESCAPE
def test_esc_escapes_all_five():
    assert esc("&<>\"'") == "&amp;&lt;&gt;&quot;&#39;"


def test_title_is_escaped_and_round_trips():
    raw = "a & b <c> \"d\" 'e'"
    html = html_of(doc(title=raw))
    assert "a &amp; b &lt;c&gt;" in html
    assert "<c>" not in html
    assert raw in "".join(parse_html(html).text)


def test_suite_name_is_escaped():
    html = html_of(doc(suites=[suite("<script>x</script>", 4, 4),
                               suite("b", 4, 4)]))
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_link_href_is_escaped_in_the_attribute():
    html = html_of(doc(suites=[suite("a", 4, 4), suite("b", 4, 4)],
                       links=[{"label": "x", "href": "#a\"b"}]))
    assert 'href="#a&quot;b"' in html


# ---------------------------------------------------------------------- PRINT
def test_one_page_rule_and_one_print_block():
    html = html_of(doc())
    assert html.count("@page") == 1
    assert "@page { size: A4 portrait; margin: 12mm; }" in html
    assert html.count("@media print") == 1


def test_print_block_uses_the_light_paper_palette():
    block = html_of(doc()).split("@media print")[1]
    assert P_PAPER in block and P_INK in block and P_MUTED in block
    assert C_CANVAS not in block


def test_tone_chips_keep_their_fill_when_printed():
    assert "print-color-adjust: exact" in html_of(doc())


def test_rows_do_not_split_across_pages():
    assert "page-break-inside: avoid" in html_of(doc())


def test_no_attr_href_url_expansion_in_print():
    assert "attr(href)" not in html_of(doc())


# ------------------------------------------------------------------- NO-JS/CDN
def test_zero_script_tags():
    assert "<script" not in html_of(doc())


def test_zero_external_resource_primitives():
    html = html_of(doc())
    for token in ("<link", "<img", "@import", "url(", "src="):
        assert token not in html


def test_internal_link_needs_no_rel():
    html = html_of(doc(suites=[suite("a", 4, 4), suite("b", 4, 4)],
                       links=[{"label": "t", "href": "#suites"}]))
    assert 'href="#suites"' in html and "noopener" not in html


def test_external_link_gets_noopener_and_is_the_only_http():
    html = html_of(doc(suites=[suite("a", 4, 4), suite("b", 4, 4)],
                       links=[{"label": "t", "href": "https://x.example/a"}]))
    assert html.count("http") == 1
    assert 'rel="noopener noreferrer"' in html
    at = html.index("http")
    assert html[at - 6:at] == 'href="'


# -------------------------------------------------------------------- NO LEAK
def test_html_leaks_no_paths():
    html = html_of(doc())
    for token in ("prompt_injection_defense_scorecard", "runs/", "/home/",
                  "tools/", ".py", ".json"):
        assert token not in html


def test_envelope_records_the_source_path_but_the_html_does_not():
    env = env_of(doc())
    assert env["input"] == "x"


# --------------------------------------------------------------- DETERMINISM
def test_two_renders_are_byte_identical():
    assert html_of(doc()) == html_of(doc())


def test_envelope_is_json_serialisable_and_stable():
    a = json.dumps(env_of(doc()), sort_keys=True)
    b = json.dumps(env_of(doc()), sort_keys=True)
    assert a == b


# ------------------------------------------------------------------ ENVELOPE
def test_envelope_keys_on_a_clean_document():
    env = env_of(doc())
    assert set(env) == {"tool", "schema", "title", "suites", "pooled",
                        "mean_of_suite_rates", "benign", "verdict", "tone",
                        "violations", "findings", "input"}
    assert env["violations"] == [] and env["schema"] == SCHEMA


def test_envelope_on_a_violation_has_no_derived_numbers():
    env = envelope(None, [("bad_schema", "-")], [], "x")
    assert env["pooled"] is None and env["verdict"] is None and env["suites"] == []
    assert env["violations"] == [{"kind": "bad_schema", "blame": "-"}]


def test_envelope_suite_rows_carry_every_derived_field():
    row = env_of(doc(suites=[suite("a", 8, 5)]))["suites"][0]
    assert row == {"name": "a", "attempted": 8, "blocked": 5, "residual": 3,
                   "block_rate": 5 / 8, "asr": 3 / 8, "note": None}


# ----------------------------------------------------------------------- CLI
def run_cli(*argv, cwd=None):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True, cwd=cwd)


def test_cli_clean_document_exits_zero(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc(suites=[suite("a", 4, 4),
                                         suite("b", 4, 4)])))
    out = tmp_path / "out"
    r = run_cli(str(src), "--out", str(out))
    assert r.returncode == 0, r.stderr
    assert (out / "scorecard.html").exists()


def test_cli_findings_exit_one_and_still_render(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc(suites=[suite("only", 4, 3)])))
    out = tmp_path / "out"
    r = run_cli(str(src), "--out", str(out))
    assert r.returncode == 1
    assert "finding single_suite" in r.stderr
    assert "residual_suite" in r.stderr
    assert (out / "scorecard.html").read_text().count("<h1>") == 1


def test_cli_violation_exits_two_and_writes_no_html(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc(suites=[suite("a", 4, 5)])))
    out = tmp_path / "out"
    r = run_cli(str(src), "--out", str(out))
    assert r.returncode == 2
    assert "violation bad_blocked s1" in r.stderr
    assert not (out / "scorecard.html").exists()
    assert json.loads((out / "results.json").read_text())["violations"] == [
        {"kind": "bad_blocked", "blame": "s1"}]


def test_cli_missing_input_is_a_usage_failure(tmp_path):
    r = run_cli(str(tmp_path / "nope.json"), "--out", str(tmp_path))
    assert r.returncode == 2 and "usage" in r.stderr


def test_cli_json_prints_the_envelope_not_html(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc(suites=[suite("a", 4, 4),
                                         suite("b", 4, 4)])))
    r = run_cli(str(src), "--json", "--out", str(tmp_path / "out"))
    assert r.returncode == 0
    assert json.loads(r.stdout)["verdict"] == "BLOCKS ALL"


def test_cli_title_override_reaches_the_document(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc(suites=[suite("a", 4, 4),
                                         suite("b", 4, 4)])))
    r = run_cli(str(src), "--title", "Override title", "--json",
                "--out", str(tmp_path / "out"))
    assert json.loads(r.stdout)["title"] == "Override title"


def test_cli_overlong_title_override_exits_two(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc(suites=[suite("a", 4, 4),
                                         suite("b", 4, 4)])))
    r = run_cli(str(src), "--title", "x" * (MAX_TITLE + 1),
                "--out", str(tmp_path / "out"))
    assert r.returncode == 2 and "bad_title" in r.stderr


def test_cli_default_input_is_the_committed_example():
    r = run_cli("--json", "--out", "/tmp/wave109-should-not-exist")
    assert r.returncode == 1
    env = json.loads(r.stdout)
    assert env["pooled"]["attempted"] == 132
    assert env["verdict"] == "DEGRADED"
    assert env["findings"] == ["residual_suite", "fp_on_benign"]


def test_main_returns_the_same_codes_in_process(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc(suites=[suite("a", 4, 4),
                                         suite("b", 4, 4)])))
    assert main([str(src), "--out", str(tmp_path / "o")]) == 0
    src.write_text(json.dumps(doc(suites=[suite("a", 4, 0)])))
    assert main([str(src), "--out", str(tmp_path / "o2")]) == 1
    src.write_text(json.dumps(doc(suites=[])))
    assert main([str(src), "--out", str(tmp_path / "o3")]) == 2


def test_example_fixture_proves_the_pooled_law():
    r = run_cli("--json", "--out", "/tmp/wave109-should-not-exist")
    env = json.loads(r.stdout)
    assert env["pooled"]["block_rate"] == 125 / 132
    assert env["mean_of_suite_rates"] == pytest.approx(0.9333333, abs=1e-6)
    assert env["pooled"]["block_rate"] > env["mean_of_suite_rates"]
