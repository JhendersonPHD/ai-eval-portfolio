#!/usr/bin/env python3
"""W365 mm2: type_scale_heading_ladder_cli — heading-LEVEL ladder laws.

Offline, tmp_path-only. No network, no clock. Every law is exercised through the
real CLI entrypoint, and every negative case asserts the law is absent, not that
the run merely succeeded.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import type_scale_heading_ladder_cli as cli  # noqa: E402

CLI = str(ROOT / "scripts" / "type_scale_heading_ladder_cli.py")

CLEAN = (
    ":root { font-size: 16px; }\n"
    "body { font-size: 1rem; }\n"
    "h1 { font-size: 2.5rem; }\n"
    "h2 { font-size: 2rem; }\n"
    "h3 { font-size: 1.5rem; }\n"
    "h4 { font-size: 1.25rem; }\n"
    "h5 { font-size: 1.125rem; }\n"
    "h6 { font-size: 1rem; }\n"
)


def run(args):
    return subprocess.run([sys.executable, CLI, *args], capture_output=True,
                          text=True)


def write(tmp_path: Path, name: str, text: str) -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def payload(out: str) -> dict:
    return json.loads(out)


def codes(out: str) -> set:
    return {f["code"] for f in json.loads(out)["findings"]}


def findings(out: str, code: str) -> list:
    return [f for f in json.loads(out)["findings"] if f["code"] == code]


# --------------------------------------------------------------- clean ladder
def test_clean_ladder_is_green(tmp_path):
    write(tmp_path, "a.css", CLEAN)
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0, r.stdout
    p = payload(r.stdout)
    assert p["errors"] == 0 and p["advisories"] == 0
    assert p["census"]["levels_declared"] == [1, 2, 3, 4, 5, 6]


def test_clean_ladder_strict_advisories_still_green(tmp_path):
    write(tmp_path, "a.css", CLEAN)
    r = run(["--root", str(tmp_path), "--json", "--strict-advisories"])
    assert r.returncode == 0, r.stdout


# --------------------------------------------------------------- H1 inverted
def test_h1_fires_when_deeper_level_is_larger(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 20px; }\nh2 { font-size: 32px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 1
    h1 = findings(r.stdout, "H1")
    assert len(h1) == 1
    assert h1[0]["levels"] == [1, 2] and h1[0]["px"] == [20.0, 32.0]


def test_h1_silent_on_descending_ladder(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: 20px; }\n")
    assert "H1" not in codes(run(["--root", str(tmp_path), "--json"]).stdout)


def test_h1_tolerance_absorbs_sub_eps_growth(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 20px; }\nh2 { font-size: 20.25px; }\n")
    r = run(["--root", str(tmp_path), "--json", "--tie-eps", "0.5"])
    assert "H1" not in codes(r.stdout)


def test_h1_fires_above_tolerance(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 20px; }\nh2 { font-size: 21px; }\n")
    r = run(["--root", str(tmp_path), "--json", "--tie-eps", "0.5"])
    assert "H1" in codes(r.stdout)


# --------------------------------------------------------------- H2 duplicate
def test_h2_fires_on_shared_rung(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: 32px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 1
    h2 = findings(r.stdout, "H2")
    assert len(h2) == 1 and h2[0]["levels"] == [1, 2]


def test_h2_fires_on_near_equal_rem_rungs(tmp_path):
    write(tmp_path, "a.css",
          ":root { font-size: 16px; }\n"
          "h1 { font-size: 2rem; }\nh2 { font-size: 2.01rem; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "H2" in codes(r.stdout)


def test_h2_silent_when_levels_differ(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: 24px; }\n")
    assert "H2" not in codes(run(["--root", str(tmp_path), "--json"]).stdout)


# --------------------------------------------------------------- H3 missing
def test_h3_fires_on_gap_in_declared_levels(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: 24px; }\n"
          "h4 { font-size: 18px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 1
    h3 = findings(r.stdout, "H3")
    assert [f["level"] for f in h3] == [3]


def test_h3_silent_on_contiguous_levels(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: 24px; }\n"
          "h3 { font-size: 18px; }\n")
    assert "H3" not in codes(run(["--root", str(tmp_path), "--json"]).stdout)


def test_h3_fires_for_every_gap_inside_the_span(tmp_path):
    # h1 + h6 with nothing between still skips h2..h5 of the outline: the span
    # is what defines the ladder, not the endpoints.
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh6 { font-size: 16px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert [f["level"] for f in findings(r.stdout, "H3")] == [2, 3, 4, 5]


def test_h3_silent_when_a_single_level_is_declared(tmp_path):
    write(tmp_path, "a.css", "h1 { font-size: 32px; }\n")
    assert "H3" not in codes(run(["--root", str(tmp_path), "--json"]).stdout)


def test_h3_counts_unresolvable_level_as_declared(tmp_path):
    # h3 is declared with an unresolvable size: it exists in the outline, so the
    # ladder must not report it as a skipped rung.
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: 24px; }\n"
          "h3 { font-size: var(--nope); }\nh4 { font-size: 18px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "H3" not in codes(r.stdout)
    assert "X1" in codes(r.stdout)


# --------------------------------------------------------------- H4 below body
def test_h4_fires_when_heading_smaller_than_body_base(tmp_path):
    write(tmp_path, "a.css",
          ":root { font-size: 16px; }\nbody { font-size: 18px; }\n"
          "h1 { font-size: 32px; }\nh2 { font-size: 14px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    h4 = findings(r.stdout, "H4")
    assert [f["level"] for f in h4] == [2]
    assert h4[0]["px"] == [14.0, 18.0]


def test_h4_ignores_stray_body_role_rule(tmp_path):
    # A `p` rule below the base must not become the base and convict headings.
    write(tmp_path, "a.css",
          ":root { font-size: 16px; }\nbody { font-size: 16px; }\n"
          "h1 { font-size: 32px; }\nh2 { font-size: 24px; }\n"
          "p { font-size: 9px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "H4" not in codes(r.stdout)
    assert "B1" in codes(r.stdout)


def test_h4_silent_when_headings_exceed_base(tmp_path):
    write(tmp_path, "a.css", CLEAN)
    assert "H4" not in codes(run(["--root", str(tmp_path), "--json"]).stdout)


# --------------------------------------------------------------- H5 forked
def test_h5_fires_when_one_level_has_two_sizes(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh1.hero { font-size: 48px; }\n"
          "h2 { font-size: 24px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    h5 = findings(r.stdout, "H5")
    assert len(h5) == 1 and h5[0]["sizes"] == [32.0, 48.0]


def test_h5_silent_on_single_size_level(tmp_path):
    write(tmp_path, "a.css", CLEAN)
    assert "H5" not in codes(run(["--root", str(tmp_path), "--json"]).stdout)


# --------------------------------------------------------------- B1 body floor
def test_b1_fires_below_default_floor(tmp_path):
    write(tmp_path, "a.css", "p { font-size: 11px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 1
    b1 = findings(r.stdout, "B1")
    assert b1[0]["px"] == 11.0


def test_b1_threshold_is_exclusive_at_the_floor(tmp_path):
    write(tmp_path, "a.css", "p { font-size: 12px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "B1" not in codes(r.stdout) and r.returncode == 0


def test_b1_knob_moves_the_floor(tmp_path):
    write(tmp_path, "a.css", "p { font-size: 11px; }\n")
    r = run(["--root", str(tmp_path), "--json", "--min-body-px", "10"])
    assert "B1" not in codes(r.stdout) and r.returncode == 0


def test_b1_resolves_rem_against_root_not_body(tmp_path):
    # body is 12px but rem is root-relative: 0.75rem must be 12px, not 9px.
    write(tmp_path, "a.css",
          ":root { font-size: 16px; }\nbody { font-size: 12px; }\n"
          "p { font-size: 0.75rem; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "B1" not in codes(r.stdout)


def test_b1_fires_on_root_relative_rem(tmp_path):
    write(tmp_path, "a.css",
          ":root { font-size: 16px; }\np { font-size: 0.625rem; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert findings(r.stdout, "B1")[0]["px"] == 10.0


# --------------------------------------------------------------- B2 microcopy
def test_b2_is_advisory_not_error(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\n.caption { font-size: 9px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0
    assert "B2" in codes(r.stdout)


def test_b2_becomes_fatal_under_strict_advisories(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\n.caption { font-size: 9px; }\n")
    r = run(["--root", str(tmp_path), "--json", "--strict-advisories"])
    assert r.returncode == 1


def test_unknown_role_below_floor_is_counted_not_convicted(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\n.widget { font-size: 8px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0
    assert payload(r.stdout)["census"]["other_below_floor"] == 1
    assert not (codes(r.stdout) & {"B1", "B2"})


# --------------------------------------------------------------- X1 unresolved
def test_x1_counts_unresolved_heading_without_level_claim(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: calc(1rem + 2px); }\n"
          "h3 { font-size: 18px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "X1" in codes(r.stdout)
    assert not (codes(r.stdout) & {"H1", "H2"})


def test_x1_on_unresolved_var(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: var(--missing); }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "X1" in codes(r.stdout)


def test_resolved_var_heading_is_graded(tmp_path):
    write(tmp_path, "a.css",
          ":root { --h2: 24px; }\n"
          "h1 { font-size: 32px; }\nh2 { font-size: var(--h2); }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "X1" not in codes(r.stdout)
    assert r.returncode == 0


# --------------------------------------------------------------- selector role
def test_non_heading_h_number_is_not_a_level(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\n.hero-1 { font-size: 8px; }\n"
          ".h1 { font-size: 9px; }\n#h2 { font-size: 9px; }\n"
          "h12 { font-size: 9px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert payload(r.stdout)["census"]["levels_declared"] == [1]
    assert payload(r.stdout)["census"]["other_below_floor"] == 4


def test_compound_selector_binds_its_heading_level(tmp_path):
    # `.card h2` is a level-2 heading, but it belongs to the `.card` ladder:
    # comparing it with the page-level bare `h1` is a cross-component claim
    # that never renders on one element.
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\n.card h2 { font-size: 40px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert payload(r.stdout)["census"]["levels_declared"] == [1, 2]
    assert codes(r.stdout) == set()


def test_inversion_inside_one_context_fires(tmp_path):
    write(tmp_path, "a.css",
          ".card h2 { font-size: 14px; }\n.card h3 { font-size: 16px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "H1" in codes(r.stdout)
    assert payload(r.stdout)["findings"][0]["context"] == ".card"


def test_combinator_does_not_split_a_context(tmp_path):
    write(tmp_path, "a.css",
          ".card > h2 { font-size: 14px; }\n.card h3 { font-size: 16px; }\n")
    assert "H1" in codes(run(["--root", str(tmp_path), "--json"]).stdout)


def test_heading_context_of_a_modifier_on_the_heading_itself():
    assert cli.heading_context("h1.hero") == ""
    assert cli.heading_context(".card h2") == ".card"
    assert cli.heading_context(".a > .b h3") == ".a .b"
    assert cli.heading_context('[data-tag="h2"] .x h4') == '[data-tag="h2"] .x'


def test_subject_compound_decides_the_role(tmp_path):
    # The rightmost compound is the subject: `body.landing-page .eyebrow`
    # styles an eyebrow, not the body, and `h2 span` styles a span.
    assert cli.css_role("body.landing-page .eyebrow") == ("microcopy", None)
    assert cli.css_role("body.landing-page .hero-signals li") == ("body", None)
    assert cli.css_role("h2 span") == ("other", None)
    assert cli.css_role("p.caption") == ("microcopy", None)
    assert cli.css_role(".prose span") == ("body", None)
    assert cli.css_role(".card > h2") == ("heading", 2)


def test_ancestor_does_not_bind_a_heading_level(tmp_path):
    # `h2 span` must not be graded as the h2 rung of the `.card` ladder.
    write(tmp_path, "a.css",
          ".card h2 { font-size: 32px; }\n.card h2 span { font-size: 40px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert codes(r.stdout) == set()
    assert payload(r.stdout)["census"]["levels_declared"] == [2]


def test_attribute_value_with_a_space_stays_one_compound():
    assert cli.split_compounds('[title="a b"] .x h2') == ['[title="a b"]', ".x", "h2"]
    assert cli.heading_context('[title="a b"] .x h2') == '[title="a b"] .x'
    assert cli.css_role('[title="a b"] h2') == ("heading", 2)


def test_heading_in_attribute_or_string_is_not_a_level(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\n"
          "[data-tag=\"h2\"] { font-size: 8px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert payload(r.stdout)["census"]["levels_declared"] == [1]


def test_selector_list_splits_per_part(tmp_path):
    write(tmp_path, "a.css", "h1, h2 { font-size: 24px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "H2" in codes(r.stdout)


# --------------------------------------------------------------- css details
def test_clamp_grades_at_minimum_bound(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: clamp(10px, 3vw, 40px); }\n"
          "h2 { font-size: 24px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "H1" in codes(r.stdout)
    assert payload(r.stdout)["census"]["clamp_sizes"] == 1


def test_media_theme_ladder_is_graded_separately(tmp_path):
    write(tmp_path, "a.css",
          ":root { font-size: 16px; }\n"
          "h1 { font-size: 32px; }\nh2 { font-size: 24px; }\n"
          "@media (prefers-color-scheme: dark) {\n"
          "  h1 { font-size: 20px; }\n  h2 { font-size: 30px; }\n}\n")
    r = run(["--root", str(tmp_path), "--json"])
    h1 = findings(r.stdout, "H1")
    assert len(h1) == 1 and h1[0]["theme"] == "media-dark"


def test_width_band_ladder_is_graded_separately(tmp_path):
    # A phone breakpoint that enlarges h2 above h1 is a different ladder from
    # the desktop one; grading them together would convict the desktop scale.
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\nh2 { font-size: 24px; }\n"
          "@media (max-width: 600px) {\n"
          "  h1 { font-size: 20px; }\n  h2 { font-size: 30px; }\n}\n")
    r = run(["--root", str(tmp_path), "--json"])
    h1 = findings(r.stdout, "H1")
    assert len(h1) == 1 and h1[0]["band"] == "other"
    assert h1[0]["context"] == ""


def test_band_base_does_not_leak_into_the_screen_ladder(tmp_path):
    # print body is 10px: headings are larger than it, but they are smaller than
    # the 16px screen base, and only the screen ladder may be convicted.
    write(tmp_path, "a.css",
          ":root { font-size: 16px; }\nbody { font-size: 16px; }\n"
          "h1 { font-size: 32px; }\nh2 { font-size: 15px; }\n"
          "@media print {\n  body { font-size: 10px; }\n}\n")
    r = run(["--root", str(tmp_path), "--json"])
    h4 = findings(r.stdout, "H4")
    assert [(f["level"], f["band"]) for f in h4] == [(2, "base")]


def test_band_without_its_own_base_inherits_the_base_band(tmp_path):
    write(tmp_path, "a.css",
          ":root { font-size: 16px; }\nbody { font-size: 16px; }\n"
          "h1 { font-size: 32px; }\n"
          "@media print {\n  h1 { font-size: 15px; }\n}\n")
    h4 = findings(run(["--root", str(tmp_path), "--json"]).stdout, "H4")
    assert [(f["level"], f["band"], f["px"]) for f in h4] == [(1, "other", [15.0, 16.0])]


def test_last_declaration_wins_for_a_level(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 20px; }\nh1 { font-size: 32px; }\n"
          "h2 { font-size: 24px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0, r.stdout


def test_font_shorthand_size_is_read(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font: 700 32px/1.2 serif; }\nh2 { font: 700 24px/1.2 serif; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0, r.stdout
    assert payload(r.stdout)["census"]["levels_declared"] == [1, 2]


def test_comment_mentioning_h3_is_not_a_level(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 32px; }\n/* h3 { font-size: 9px; } */\n"
          "h2 { font-size: 24px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert payload(r.stdout)["census"]["levels_declared"] == [1, 2]


def test_html_style_block_is_scanned(tmp_path):
    write(tmp_path, "a.html",
          "<html><head><style>\n"
          "h1 { font-size: 20px; }\nh2 { font-size: 32px; }\n"
          "</style></head><body>x</body></html>\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert "H1" in codes(r.stdout)


# --------------------------------------------------------------- json side
def test_json_dtcg_ladder_laws(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "typography": {
            "h1": {"$value": "32px", "$type": "dimension"},
            "h2": {"$value": "40px", "$type": "dimension"},
            "h4": {"$value": "18px", "$type": "dimension"},
            "body": {"$value": "16px", "$type": "dimension"},
        }}))
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 1
    got = codes(r.stdout)
    assert got == {"H1", "H3"}


def test_json_numeric_values_are_px(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "typography": {"h1": {"size_px": 32}, "h2": {"size_px": 32}}}))
    r = run(["--root", str(tmp_path), "--json"])
    assert "H2" in codes(r.stdout)


def test_json_alias_resolves(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "font": {
            "base": {"$value": "16px", "$type": "dimension"},
            "h1": {"$value": "32px", "$type": "dimension"},
            "h2": {"$value": "{font.h1}", "$type": "dimension"},
        }}))
    r = run(["--root", str(tmp_path), "--json"])
    assert "H2" in codes(r.stdout)
    assert payload(r.stdout)["census"]["json_aliases_resolved"] == 1


def test_json_unresolvable_alias_is_not_graded(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "font": {
            "h1": {"$value": "32px", "$type": "dimension"},
            "h2": {"$value": "{font.nope}", "$type": "dimension"},
        }}))
    r = run(["--root", str(tmp_path), "--json"])
    assert "X1" in codes(r.stdout)
    assert "H1" not in codes(r.stdout)
    assert payload(r.stdout)["census"]["json_alias_unresolved"] == 1


def test_json_body_floor_fires(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "typography": {
            "h1": {"$value": "32px", "$type": "dimension"},
            "body": {"$value": "10px", "$type": "dimension"},
        }}))
    r = run(["--root", str(tmp_path), "--json"])
    assert findings(r.stdout, "B1")[0]["px"] == 10.0


def test_json_microcopy_is_advisory(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "typography": {
            "h1": {"$value": "32px", "$type": "dimension"},
            "caption": {"$value": "9px", "$type": "dimension"},
        }}))
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0 and "B2" in codes(r.stdout)


def test_json_typography_composite_fontsize(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "typography": {
            "h1": {"$type": "typography",
                   "$value": {"fontSize": "32px", "lineHeight": 1.2}},
            "h2": {"$type": "typography",
                   "$value": {"fontSize": "24px", "lineHeight": 1.2}},
        }}))
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0, r.stdout


def test_json_legacy_named_entries(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "tokens": [
            {"name": "heading-1", "size_px": 32},
            {"name": "heading-2", "size_px": 40},
            {"name": "body", "size_px": 16},
        ]}))
    r = run(["--root", str(tmp_path), "--json"])
    assert "H1" in codes(r.stdout)


def test_json_non_size_tokens_are_ignored(tmp_path):
    write(tmp_path, "tokens.json", json.dumps({
        "color": {"primary": {"$value": "#0af", "$type": "color"}},
        "typography": {
            "h1": {"$value": "32px", "$type": "dimension"},
            "h2": {"$value": "24px", "$type": "dimension"},
        }}))
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0, r.stdout
    assert payload(r.stdout)["census"]["json_leaves"] == 2


def test_json_line_numbers_point_at_the_token(tmp_path):
    write(tmp_path, "tokens.json",
          '{\n "typography": {\n'
          '  "h1": {"$value": "32px", "$type": "dimension"},\n'
          '  "h2": {"$value": "40px", "$type": "dimension"}\n }}\n')
    r = run(["--root", str(tmp_path), "--json"])
    assert findings(r.stdout, "H1")[0]["line"] == 4


def test_unparsable_json_is_input_law(tmp_path):
    write(tmp_path, "bad.json", "{ not json ")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 2 and "input law" in r.stderr


# --------------------------------------------------------------- exit codes
def test_no_root_is_input_law():
    r = run(["--json"])
    assert r.returncode == 2 and "no --root" in r.stderr


def test_missing_root_is_input_law(tmp_path):
    r = run(["--root", str(tmp_path / "nope"), "--json"])
    assert r.returncode == 2


def test_empty_scope_is_input_law(tmp_path):
    (tmp_path / "readme.txt").write_text("x", encoding="utf-8")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 2 and "no CSS/HTML/JSON" in r.stderr


def test_vacuous_scope_is_input_law(tmp_path):
    write(tmp_path, "a.css", ".x { color: red; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 2 and "vacuous" in r.stderr


def test_negative_max_findings_is_input_law(tmp_path):
    write(tmp_path, "a.css", CLEAN)
    r = run(["--root", str(tmp_path), "--json", "--max-findings", "-1"])
    assert r.returncode == 2


def test_zero_min_body_px_is_input_law(tmp_path):
    write(tmp_path, "a.css", CLEAN)
    r = run(["--root", str(tmp_path), "--json", "--min-body-px", "0"])
    assert r.returncode == 2


def test_protected_tree_is_boundary_law():
    r = run(["--root", "/home/jonathon/ZWork", "--json"])
    assert r.returncode == 3 and "ZWork" not in r.stderr


def test_lan_literal_in_args_is_boundary_law():
    r = run(["--root", "/srv/192.168.1.20/site", "--json"])
    assert r.returncode == 3 and "192.168" not in r.stderr


def test_banned_vocabulary_in_content_is_boundary_law(tmp_path):
    write(tmp_path, "a.css", "h1 { font-size: 32px; } /* nude */\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 3 and "nude" not in r.stderr


def test_output_path_inside_protected_tree_is_refused(tmp_path):
    write(tmp_path, "a.css", CLEAN)
    r = run(["--root", str(tmp_path), "--json-out", "/home/jonathon/ZWork/x.json"])
    assert r.returncode == 3


# --------------------------------------------------------------- outputs
def test_json_out_and_md_out_are_written(tmp_path):
    write(tmp_path, "a.css", "h1 { font-size: 20px; }\nh2 { font-size: 32px; }\n")
    j, m = tmp_path / "o.json", tmp_path / "o.md"
    r = run(["--root", str(tmp_path), "--json-out", str(j), "--md-out", str(m)])
    assert r.returncode == 1 and r.stdout == ""
    assert json.loads(j.read_text())["by_law"] == {"H1": 1}
    assert "H1" in m.read_text()


def test_output_is_byte_deterministic(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 20px; }\nh2 { font-size: 32px; }\n"
          "p { font-size: 9px; }\n")
    a = run(["--root", str(tmp_path), "--json"]).stdout
    b = run(["--root", str(tmp_path), "--json"]).stdout
    assert a == b


def test_max_findings_truncates(tmp_path):
    write(tmp_path, "a.css",
          "h1 { font-size: 20px; }\nh2 { font-size: 32px; }\n"
          "h3 { font-size: 40px; }\np { font-size: 9px; }\n")
    r = run(["--root", str(tmp_path), "--json", "--max-findings", "1"])
    p = payload(r.stdout)
    assert len(p["findings"]) == 1 and p["errors"] == 3


def test_exclude_pattern_drops_files(tmp_path):
    write(tmp_path, "a.css", "h1 { font-size: 20px; }\nh2 { font-size: 32px; }\n")
    write(tmp_path, "vendor.css", "h1 { font-size: 20px; }\n")
    r = run(["--root", str(tmp_path), "--json", "--exclude", "vendor.css"])
    assert r.returncode == 1
    assert payload(r.stdout)["census"]["css_files"] == 1


def test_node_modules_is_skipped(tmp_path):
    write(tmp_path, "a.css", CLEAN)
    write(tmp_path, "node_modules/b.css",
          "h1 { font-size: 20px; }\nh2 { font-size: 32px; }\n")
    r = run(["--root", str(tmp_path), "--json"])
    assert r.returncode == 0, r.stdout
    assert payload(r.stdout)["census"]["css_files"] == 1


# --------------------------------------------------------------- module level
def test_root_element_rule_rejects_body():
    assert cli.root_element_rule(":root")
    assert cli.root_element_rule("html, :root")
    assert not cli.root_element_rule("body")
    assert not cli.root_element_rule("html, body")


def test_base_element_rule_accepts_body():
    assert cli.base_element_rule("html, body")
    assert not cli.base_element_rule("body .prose")


def test_css_role_classification():
    assert cli.css_role("h1") == ("heading", 1)
    assert cli.css_role(".card h6") == ("heading", 6)
    assert cli.css_role("p") == ("body", None)
    assert cli.css_role(".prose") == ("body", None)
    assert cli.css_role(".caption") == ("microcopy", None)
    assert cli.css_role(".hero-1") == ("other", None)
    assert cli.css_role("h12") == ("other", None)


def test_json_role_classification():
    assert cli.json_role("typography.h1") == ("heading", 1)
    assert cli.json_role("font.heading-3") == ("heading", 3)
    assert cli.json_role("typography.body") == ("body", None)
    assert cli.json_role("font.caption") == ("microcopy", None)
    assert cli.json_role("color.primary") == ("other", None)


def test_law_titles_are_complete():
    assert set(cli.LAW_TITLE) == set(cli.LAW_ORDER)
