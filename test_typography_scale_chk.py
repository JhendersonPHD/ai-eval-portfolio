"""Behaviour tests for typography_scale_chk.

The fixture ``LIVE_INDEX`` is the computed-style extraction measured from
``site/index.html`` with Playwright on 2027-01-01 (1440x900 and 390x844). It is
a literal, not a re-measurement: these tests run offline with no browser, and
they pin the real defects on that page.
"""
from __future__ import annotations

import pytest

import typography_scale_chk as tsc

# selector, role, level, font-size, line-height as getComputedStyle returned them.
LIVE_INDEX = [
    {"selector": "h1", "font_size": "62px", "line_height": "65.72px", "viewport": "desktop"},
    {"selector": "h2", "font_size": "38px", "line_height": "41.04px", "viewport": "desktop"},
    {"selector": "h3", "font_size": "16.8px", "line_height": "27.216px", "viewport": "desktop"},
    {"selector": "h4", "font_size": "14.5px", "line_height": "23.49px", "viewport": "desktop"},
    {"selector": "p", "font_size": "15.12px", "line_height": "23.436px", "viewport": "desktop"},
    {"selector": "li", "font_size": "16px", "line_height": "25.92px", "viewport": "desktop"},
    {"selector": "body", "font_size": "16px", "line_height": "25.92px", "viewport": "desktop"},
    {"selector": "h1", "font_size": "32px", "line_height": "33.92px", "viewport": "mobile"},
    {"selector": "h2", "font_size": "25px", "line_height": "27px", "viewport": "mobile"},
    {"selector": "h3", "font_size": "16.8px", "line_height": "27.216px", "viewport": "mobile"},
    {"selector": "h4", "font_size": "14.5px", "line_height": "23.49px", "viewport": "mobile"},
    {"selector": "p", "font_size": "15px", "line_height": "23.25px", "viewport": "mobile"},
    {"selector": "li", "font_size": "16px", "line_height": "25.92px", "viewport": "mobile"},
    {"selector": "body", "font_size": "16px", "line_height": "25.92px", "viewport": "mobile"},
]

CLEAN = [
    {"selector": "h1", "font_size": "48px", "line_height": "52.8px"},
    {"selector": "h2", "font_size": "36px", "line_height": "39.6px"},
    {"selector": "h3", "font_size": "27px", "line_height": "29.7px"},
    {"selector": "p", "font_size": "16px", "line_height": "24px"},
    {"selector": "body", "font_size": "16px", "line_height": "24px"},
]


def codes(report, viewport=None):
    return {f["code"] for f in report["findings"]
            if viewport is None or f["viewport"] == viewport}


def by_code(report, code):
    return [f for f in report["findings"] if f["code"] == code]


# ------------------------------------------------------------------ resolving

def test_px_rem_em_percent_and_unitless_resolution():
    assert tsc.resolve_px("62px") == 62.0
    assert tsc.resolve_px("1.5rem", root_px=16.0) == 24.0
    # em and % on line-height are relative to the element's OWN font size.
    assert tsc.resolve_px("1.5em", font_size_px=20.0) == 30.0
    assert tsc.resolve_px("150%", font_size_px=20.0) == 30.0
    assert tsc.resolve_px("1.5", font_size_px=20.0) == 30.0


def test_number_is_absolute_px_never_a_multiplier():
    # A bare 1.5 as a line-height is ambiguous, so a number means px and only a
    # string can mean a multiplier.
    assert tsc.resolve_px(1.5, font_size_px=20.0) == 1.5
    assert tsc.resolve_px("1.5", font_size_px=20.0) == 30.0


def test_unresolvable_values_return_none_rather_than_guessing():
    for raw in ("normal", "calc(1rem + 2px)", "var(--lh)", "inherit", "", "12pt"):
        assert tsc.resolve_px(raw) is None
    # Relative units with nothing to resolve against.
    assert tsc.resolve_px("1.5em") is None
    assert tsc.resolve_px("150%") is None
    assert tsc.resolve_px("1.5") is None
    assert tsc.resolve_px(None) is None


def test_bad_length_type_and_bool_raise():
    with pytest.raises(tsc.TypographyError):
        tsc.resolve_px(True)
    with pytest.raises(tsc.TypographyError):
        tsc.resolve_px(["16px"])


# ------------------------------------------------------------------ ratio law

def test_clean_scale_has_no_findings():
    rep = tsc.check_scale(CLEAN)
    assert rep["findings"] == []
    assert rep["totals"]["violations"] == 0
    assert rep["schema"] == tsc.SCHEMA


def test_ratio_is_measured_against_the_body_baseline():
    rep = tsc.check_scale(CLEAN)
    vp = rep["viewports"][0]
    assert vp["body_px"] == 16.0
    assert vp["heading_ratios"] == {1: 3.0, 2: 2.25, 3: 27 / 16}


def test_heading_smaller_than_body_is_a_violation_not_a_rung_order_bug():
    # h1 > h2 > h3 > h4 is perfectly ordered in px; h4 is still below the body.
    rep = tsc.check_scale([s for s in LIVE_INDEX if s["viewport"] == "desktop"])
    assert "heading_not_larger_than_body" in codes(rep)
    f = by_code(rep, "heading_not_larger_than_body")[0]
    assert f["selector"] == "h4"
    assert f["severity"] == tsc.VIOLATION
    assert "0.91x" in f["detail"]


def test_heading_between_body_and_min_ratio_is_a_violation():
    rep = tsc.check_scale([s for s in LIVE_INDEX if s["viewport"] == "desktop"])
    below = {f["selector"] for f in by_code(rep, "heading_ratio_below_min")}
    assert below == {"h3"}


def test_ratio_floor_is_configurable():
    styles = [s for s in LIVE_INDEX if s["viewport"] == "desktop"]
    strict = tsc.check_scale(styles, min_heading_ratio=3.0)
    assert {f["selector"] for f in by_code(strict, "heading_ratio_below_min")} == {"h2", "h3"}
    loose = tsc.check_scale(styles, min_heading_ratio=1.0)
    assert by_code(loose, "heading_ratio_below_min") == []


def test_body_baseline_is_the_median_not_the_smallest_body_size():
    # One 11px caption among 16px body text must not drag the baseline down and
    # make every heading look proportionally larger.
    styles = CLEAN + [{"selector": "figcaption", "font_size": "11px", "line_height": "16px"}]
    rep = tsc.check_scale(styles)
    assert rep["viewports"][0]["body_px"] == 16.0
    assert rep["viewports"][0]["heading_ratios"][3] == pytest.approx(27 / 16)


def test_explicit_body_px_overrides_the_inferred_baseline():
    rep = tsc.check_scale(CLEAN, body_px=24.0)
    assert rep["viewports"][0]["body_px"] == 24.0
    assert rep["viewports"][0]["heading_ratios"][3] == pytest.approx(27 / 24)
    assert "heading_not_larger_than_body" not in codes(rep)


def test_no_body_text_and_no_explicit_baseline_is_refused():
    with pytest.raises(tsc.TypographyError, match="no resolvable body text"):
        tsc.check_scale([{"selector": "h1", "font_size": "32px", "line_height": "38px"}])


# ----------------------------------------------------------------- level order

def test_deeper_level_larger_than_the_level_above_is_an_inversion():
    styles = [
        {"selector": "h2", "font_size": "24px", "line_height": "30px"},
        {"selector": "h3", "font_size": "32px", "line_height": "38px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    rep = tsc.check_scale(styles)
    f = by_code(rep, "level_ratio_inversion")
    assert len(f) == 1 and f[0]["selector"] == "h3" and f[0]["severity"] == tsc.VIOLATION


def test_only_adjacent_declared_levels_are_compared():
    # h1 and h3 present with h2 absent: a gap is not an inversion.
    styles = [
        {"selector": "h1", "font_size": "24px", "line_height": "30px"},
        {"selector": "h3", "font_size": "32px", "line_height": "38px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    assert by_code(tsc.check_scale(styles), "level_ratio_inversion") == []


def test_equal_ratios_are_not_an_inversion_within_tie_eps():
    styles = [
        {"selector": "h2", "font_size": "24px", "line_height": "30px"},
        {"selector": "h3", "font_size": "24.05px", "line_height": "30px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    assert by_code(tsc.check_scale(styles), "level_ratio_inversion") == []


# -------------------------------------------------------------- leading bounds

def test_body_leading_below_the_floor_is_a_violation():
    styles = [
        {"selector": "h1", "font_size": "48px", "line_height": "52px"},
        {"selector": "p", "font_size": "16px", "line_height": "20px"},
    ]
    rep = tsc.check_scale(styles)
    f = by_code(rep, "body_leading_below_min")
    assert len(f) == 1 and f[0]["selector"] == "p" and "1.25x" in f[0]["detail"]


def test_heading_leading_below_the_em_box_is_a_violation():
    styles = [
        {"selector": "h1", "font_size": "48px", "line_height": "40px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    f = by_code(tsc.check_scale(styles), "heading_leading_below_em")
    assert len(f) == 1 and f[0]["selector"] == "h1" and f[0]["severity"] == tsc.VIOLATION


def test_heading_leading_above_the_band_is_advisory_only():
    styles = [
        {"selector": "h1", "font_size": "48px", "line_height": "96px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    rep = tsc.check_scale(styles)
    f = by_code(rep, "heading_leading_above_max")
    assert len(f) == 1 and f[0]["severity"] == tsc.ADVISORY
    assert rep["totals"]["violations"] == 0


def test_tight_display_leading_on_the_live_page_passes_the_heading_band():
    # h1 62px / 65.72px = 1.06x and h2 38px / 41.04px = 1.08x: inside the
    # 1.0-1.5 heading band, so no heading-leading finding for them even though
    # both sit below the 1.5 body floor. h3/h4 inherit the 1.62x body leading
    # and are correctly flagged loose (advisory, not a violation).
    rep = tsc.check_scale([s for s in LIVE_INDEX if s["viewport"] == "desktop"])
    assert by_code(rep, "heading_leading_below_em") == []
    assert by_code(rep, "body_leading_below_min") == []
    loose = {f["selector"] for f in by_code(rep, "heading_leading_above_max")}
    assert loose == {"h3", "h4"}
    assert rep["totals"]["violations"] == 2  # h3 ratio + h4 below body


def test_leading_band_bounds_are_configurable():
    styles = [s for s in LIVE_INDEX if s["viewport"] == "desktop"]
    rep = tsc.check_scale(styles, min_heading_leading=1.1)
    assert {f["selector"] for f in by_code(rep, "heading_leading_below_em")} == {"h1", "h2"}


def test_missing_leading_is_reported_not_guessed():
    styles = [
        {"selector": "h1", "font_size": "48px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    rep = tsc.check_scale(styles)
    assert rep["viewports"][0]["entries"][0]["leading_ratio"] is None
    assert by_code(rep, "leading_unresolvable") == []  # absent is not unresolvable
    assert by_code(rep, "body_leading_below_min") == []


def test_unresolvable_leading_is_advisory_and_does_not_stop_the_ratio_laws():
    styles = [
        {"selector": "h1", "font_size": "48px", "line_height": "normal"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    rep = tsc.check_scale(styles)
    assert [f["selector"] for f in by_code(rep, "leading_unresolvable")] == ["h1"]
    assert rep["totals"]["violations"] == 0


def test_unresolvable_size_is_advisory_and_excluded_from_the_baseline():
    styles = [
        {"selector": "h1", "font_size": "var(--h1)", "line_height": "52px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    rep = tsc.check_scale(styles)
    assert [f["selector"] for f in by_code(rep, "size_unresolvable")] == ["h1"]
    assert rep["viewports"][0]["body_px"] == 16.0


# ------------------------------------------------------------------ viewports

def test_viewports_are_graded_separately():
    rep = tsc.check_scale(LIVE_INDEX)
    assert [v["viewport"] for v in rep["viewports"]] == ["desktop", "mobile"]
    assert rep["viewports"][0]["heading_ratios"][1] == pytest.approx(62 / 16)
    assert rep["viewports"][1]["heading_ratios"][1] == pytest.approx(32 / 16)


def test_hierarchy_collapsing_at_a_narrower_viewport_is_caught():
    styles = [
        {"selector": "h3", "font_size": "32px", "line_height": "38px", "viewport": "desktop"},
        {"selector": "p", "font_size": "16px", "line_height": "24px", "viewport": "desktop"},
        {"selector": "h3", "font_size": "18px", "line_height": "22px", "viewport": "mobile"},
        {"selector": "p", "font_size": "16px", "line_height": "24px", "viewport": "mobile"},
    ]
    f = by_code(tsc.check_scale(styles), "ratio_collapse")
    assert len(f) == 1
    assert f[0]["viewport"] == "mobile" and f[0]["selector"] == "h3"
    assert "desktop" in f[0]["detail"] and "1.12x" in f[0]["detail"]


def test_no_collapse_when_a_level_fails_at_every_viewport():
    styles = [
        {"selector": "h3", "font_size": "18px", "line_height": "22px", "viewport": "desktop"},
        {"selector": "p", "font_size": "16px", "line_height": "24px", "viewport": "desktop"},
        {"selector": "h3", "font_size": "18px", "line_height": "22px", "viewport": "mobile"},
        {"selector": "p", "font_size": "16px", "line_height": "24px", "viewport": "mobile"},
    ]
    assert by_code(tsc.check_scale(styles), "ratio_collapse") == []


def test_single_viewport_emits_no_cross_viewport_findings():
    assert by_code(tsc.check_scale(CLEAN), "ratio_collapse") == []
    assert by_code(tsc.check_scale(CLEAN), "baseline_shift") == []


def test_body_baseline_shifting_across_viewports_is_advisory():
    styles = [
        {"selector": "h1", "font_size": "48px", "line_height": "52px", "viewport": "desktop"},
        {"selector": "p", "font_size": "16px", "line_height": "24px", "viewport": "desktop"},
        {"selector": "h1", "font_size": "48px", "line_height": "52px", "viewport": "mobile"},
        {"selector": "p", "font_size": "18px", "line_height": "27px", "viewport": "mobile"},
    ]
    f = by_code(tsc.check_scale(styles), "baseline_shift")
    assert len(f) == 1 and f[0]["severity"] == tsc.ADVISORY
    assert "desktop 16px" in f[0]["detail"] and "mobile 18px" in f[0]["detail"]


# --------------------------------------------------------------------- roles

def test_role_and_level_are_inferred_from_the_selector():
    rep = tsc.check_scale(CLEAN)
    entries = {e["selector"]: e for e in rep["viewports"][0]["entries"]}
    assert (entries["h2"]["role"], entries["h2"]["level"]) == ("heading", 2)
    assert (entries["p"]["role"], entries["p"]["level"]) == ("body", None)


def test_explicit_role_overrides_selector_inference():
    # A styled div acting as a heading must be graded as a heading.
    styles = [
        {"selector": "div.hero-title", "role": "heading", "level": 1,
         "font_size": "18px", "line_height": "22px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    rep = tsc.check_scale(styles)
    assert "heading_ratio_below_min" in codes(rep)
    assert rep["viewports"][0]["entries"][0]["role"] == "heading"
    assert rep["viewports"][0]["heading_ratios"] == {1: pytest.approx(18 / 16)}


def test_unknown_selector_defaults_to_body():
    styles = [
        {"selector": "span.kicker", "font_size": "20px", "line_height": "30px"},
        {"selector": "p", "font_size": "16px", "line_height": "24px"},
    ]
    rep = tsc.check_scale(styles)
    assert rep["viewports"][0]["entries"][0]["role"] == "body"
    assert rep["totals"]["headings"] == 0


def test_heading_without_a_level_is_refused():
    with pytest.raises(tsc.TypographyError, match="heading with no level"):
        tsc.check_scale([{"selector": "div", "role": "heading", "font_size": "32px"},
                         {"selector": "p", "font_size": "16px"}])


def test_body_text_carrying_a_heading_level_is_refused():
    with pytest.raises(tsc.TypographyError, match="body text with a heading level"):
        tsc.check_scale([{"selector": "p", "role": "body", "level": 2, "font_size": "16px"}])


# --------------------------------------------------------------- input guards

def test_airgap_words_in_a_selector_are_refused():
    for bad in ("l2-card", "glassthorn-hero", "nsfw-title", "Probate-h1"):
        with pytest.raises(tsc.TypographyError, match="air-gap"):
            tsc.check_scale([{"selector": bad, "font_size": "32px"},
                             {"selector": "p", "font_size": "16px"}])


def test_raw_lan_ip_in_a_selector_is_refused():
    for bad in ("192.168.1.20 h1", "10.0.0.4", "172.16.3.9-title"):
        with pytest.raises(tsc.TypographyError, match="LAN IP"):
            tsc.check_scale([{"selector": bad, "font_size": "32px"},
                             {"selector": "p", "font_size": "16px"}])


def test_public_addresses_are_not_mistaken_for_lan_ips():
    styles = [{"selector": "h1.v1.2.3.4", "font_size": "32px", "line_height": "38px"},
              {"selector": "p", "font_size": "16px", "line_height": "24px"}]
    assert tsc.check_scale(styles)["totals"]["styles"] == 2


@pytest.mark.parametrize("bad", [
    [], None, "h1", [("h1", "32px")], {}, [{"font_size": "32px"}],
    [{"selector": "  ", "font_size": "32px"}],
    [{"selector": "h1"}],
    [{"selector": "h1", "font_size": "32px", "role": "banner"}],
    [{"selector": "h1", "font_size": "32px", "level": 7}],
    [{"selector": "h1", "font_size": "32px", "viewport": 390}],
])
def test_malformed_styles_raise(bad):
    with pytest.raises(tsc.TypographyError):
        tsc.check_scale(bad)


@pytest.mark.parametrize("kwargs", [
    {"min_heading_ratio": 0},
    {"min_heading_ratio": -1},
    {"min_body_leading": "1.5"},
    {"min_heading_leading": True},
    {"min_heading_leading": 2.0, "max_heading_leading": 1.0},
    {"root_px": 0},
    {"tie_eps": -0.1},
    {"body_px": -16},
])
def test_bad_thresholds_raise(kwargs):
    with pytest.raises(tsc.TypographyError):
        tsc.check_scale(CLEAN, **kwargs)


# ------------------------------------------------------------------ reporting

def test_findings_are_sorted_and_the_report_is_deterministic():
    a = tsc.check_scale(LIVE_INDEX)
    b = tsc.check_scale(list(reversed(LIVE_INDEX)))
    assert a["findings"] == b["findings"]
    keys = [(f["viewport"], f["code"], f["selector"]) for f in a["findings"]]
    assert keys == sorted(keys)


def test_totals_match_the_findings():
    rep = tsc.check_scale(LIVE_INDEX)
    t = rep["totals"]
    assert t["styles"] == len(LIVE_INDEX)
    assert t["viewports"] == 2
    assert t["headings"] == 8
    assert t["findings"] == len(rep["findings"])
    assert t["violations"] + t["advisories"] == t["findings"]
    assert sum(1 for f in rep["findings"] if f["severity"] == tsc.VIOLATION) == t["violations"]


def test_summarise_lists_the_codes_present():
    s = tsc.summarise(tsc.check_scale(LIVE_INDEX))
    assert s["styles"] == len(LIVE_INDEX)
    assert "heading_not_larger_than_body" in s["codes"]
    assert s["codes"] == sorted(s["codes"])


def test_render_markdown_has_a_row_per_style_and_every_finding():
    rep = tsc.check_scale(LIVE_INDEX)
    md = tsc.render_markdown(rep)
    for st in LIVE_INDEX:
        assert f"| `{st['selector']}` |" in md
    for f in rep["findings"]:
        assert f["code"] in md
    assert tsc.SCHEMA in md
    assert md.endswith("\n")


def test_render_markdown_states_no_findings_for_a_clean_scale():
    assert "No findings." in tsc.render_markdown(tsc.check_scale(CLEAN))
