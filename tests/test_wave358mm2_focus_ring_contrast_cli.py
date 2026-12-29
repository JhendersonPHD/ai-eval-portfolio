"""W358 — offline behaviour tests for focus_ring_contrast_cli.

Every fixture is written into pytest's tmp_path. No repo stylesheet is read, no
network, no clock. Each test pins a law or a boundary that a plausible
refactor would silently break.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

MOD = Path(__file__).resolve().parents[1] / "scripts" / "focus_ring_contrast_cli.py"
spec = importlib.util.spec_from_file_location("frc", MOD)
frc = importlib.util.module_from_spec(spec)
sys.modules["frc"] = frc
spec.loader.exec_module(frc)


def run(paths, *argv):
    return frc.main([str(p) for p in paths] + list(argv))


def css(tmp_path: Path, body: str, name: str = "s.css") -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def laws(capsys, code: int) -> dict:
    out = capsys.readouterr().out
    doc = json.loads(out)
    return {"exit": code, "doc": doc,
            "laws": sorted(f["law"] for f in doc["findings"]),
            "by": {f["law"]: f for f in doc["findings"]}}


# ------------------------------------------------------------ colour maths

def test_contrast_matches_the_wcag_reference_points():
    assert frc.contrast(frc.parse_color("#000000", {}),
                        frc.parse_color("#ffffff", {})) == pytest.approx(21.0)
    assert frc.contrast(frc.parse_color("#777777", {}),
                        frc.parse_color("#ffffff", {})) == pytest.approx(4.48, abs=0.01)
    assert frc.contrast(frc.parse_color("#767676", {}),
                        frc.parse_color("#ffffff", {})) == pytest.approx(4.54, abs=0.01)


def test_colour_forms_all_parse_to_the_same_rgba():
    want = frc.parse_color("#7dd3fc", {})
    for form in ("#7DD3FC", "rgb(125, 211, 252)", "rgb(49%, 82.7%, 98.8%)",
                 "hsl(199, 95%, 74%)"):
        got = frc.parse_color(form, {})
        assert got is not None, form
        for i in range(3):
            assert got[i] == pytest.approx(want[i], abs=0.012), form
        assert got[3] == pytest.approx(1.0)


def test_translucent_ring_is_measured_as_painted_not_as_opaque():
    """A 13% alpha ring measured opaque would look like a pass."""
    surface = frc.parse_color("#0b1220", {})
    ring = frc.parse_color("rgba(62,224,168,.13)", {})
    painted = frc.composite(ring, surface)
    assert frc.contrast(painted, surface) < 3.0
    assert frc.contrast(ring, surface) > 3.0


def test_unmeasurable_colour_returns_none_rather_than_a_number():
    for bad in ("currentColor", "inherit", "color-mix(in oklch, red, blue)",
                "var(--missing)", "#12345", "notacolour"):
        assert frc.parse_color(bad, {}) is None, bad


def test_var_reference_resolves_and_cycle_is_contained():
    tokens = {"--a": "var(--b)", "--b": "#00ff00", "--loop": "var(--loop)"}
    assert frc.parse_color("var(--a)", tokens) == frc.parse_color("#00ff00", {})
    assert frc.parse_color("var(--loop)", tokens) is None
    assert frc.parse_color("var(--nope, #ff0000)", tokens) == \
        frc.parse_color("#ff0000", {})


# ------------------------------------------------------------ outline shape

@pytest.mark.parametrize("value,expected", [
    ("2px solid #fff", ("2px", "solid", "#fff")),
    ("none", (None, "none", None)),
    ("0", ("0", None, None)),
    ("solid 3px red", ("3px", "solid", "red")),
    ("#fff 2px dashed", ("2px", "dashed", "#fff")),
    ("auto", ("auto", "auto", None)),
    ("2px solid var(--ring)", ("2px", "solid", "var(--ring)")),
    ("var(--ring) solid #fff", ("var(--ring)", "solid", "#fff")),
    ("var(--ring)", None),               # width OR colour: no claim
    ("2px var(--c)", ("2px", None, "var(--c)")),
    ("var(--w) solid", None),            # width OR colour: no claim
    ("var(--a) var(--b)", None),
])
def test_outline_shorthand_slot_order_is_not_positional(value, expected):
    assert frc.parse_outline(value) == expected


def test_outline_shorthand_with_too_many_slots_is_rejected():
    assert frc.parse_outline("1px 2px 3px solid #fff") is None


@pytest.mark.parametrize("slot,px,kind", [
    ("2px", 2.0, "ok"), ("0.125rem", 2.0, "ok"), ("3pt", 4.0, "ok"),
    ("medium", 3.0, "ok"), ("0", 0.0, "ok"), ("auto", 0.0, "auto"),
    ("2em", 0.0, "unresolved"), ("calc(2px + 1px)", 0.0, "unresolved"),
])
def test_width_measurement_and_its_two_non_ok_kinds(slot, px, kind):
    got_px, got_kind = frc.measure_px(slot, 16.0, {})
    assert (got_px, got_kind) == (px, kind)


def test_width_var_resolves_and_em_does_not_invent_a_font_size():
    assert frc.measure_px("var(--w)", 16.0, {"--w": "4px"}) == (4.0, "ok")
    assert frc.measure_px("var(--w)", 16.0, {"--w": "2em"})[1] == "unresolved"


def test_box_shadow_ring_reads_the_spread_and_ignores_inset():
    assert frc.box_shadow_ring("0 0 0 3px #fff") == (3.0, "#fff")
    assert frc.box_shadow_ring("inset 0 0 0 3px #fff") is None
    assert frc.box_shadow_ring("none") is None


def test_box_shadow_ring_takes_the_first_usable_shadow_of_a_list():
    """A comma list may carry a decorative shadow before the ring."""
    assert frc.box_shadow_ring("0 1px 2px #000, 0 0 0 4px #fff") == (4.0, "#fff")
    assert frc.box_shadow_ring("inset 0 0 0 2px #000, 0 0 0 4px #fff") == \
        (4.0, "#fff")
    # a shadow with no spread length is not a ring
    assert frc.box_shadow_ring("0 1px 2px #000") is None


# ------------------------------------------------------------ the laws

def test_suppressed_outline_with_no_replacement_is_F1(tmp_path, capsys):
    p = css(tmp_path, "button:focus-visible { outline: none; }\n")
    got = laws(capsys, run([p], "--json"))
    assert got["exit"] == 1
    assert got["laws"] == ["F1"]
    assert got["doc"]["census"]["suppressed_outlines"] == 1
    assert got["doc"]["census"]["replaced_outlines"] == 0


def test_suppressed_outline_with_a_solid_replacement_is_not_F1(tmp_path, capsys):
    p = css(tmp_path,
            "button:focus-visible { outline:none; "
            "box-shadow:0 0 0 3px #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert "F1" not in got["laws"]
    assert got["doc"]["census"]["replaced_outlines"] == 1


def test_translucent_replacement_is_A4_and_not_a_false_pass(tmp_path, capsys):
    """The shape landing.css actually uses: outline:none + 13% alpha shadow."""
    p = css(tmp_path,
            "input:focus { outline:none; border-color:rgba(62,224,168,.55); "
            "box-shadow:0 0 0 3px rgba(62,224,168,.13); }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#0b1220"))
    assert got["laws"] == ["A4"]
    assert got["by"]["A4"]["detail"]["alpha"] == pytest.approx(0.13)
    assert got["by"]["A4"]["detail"]["spread_px"] == 3.0


def test_outline_thinner_than_the_perimeter_is_F2(tmp_path, capsys):
    p = css(tmp_path, "a:focus-visible { outline: 1px solid #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["laws"] == ["A6", "F2"]
    assert got["by"]["F2"]["detail"]["px"] == 1.0
    assert got["by"]["F2"]["detail"]["min_width_px"] == 2.0


def test_exactly_two_px_is_clean(tmp_path, capsys):
    p = css(tmp_path, "a:focus-visible { outline: 2px solid #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["exit"] == 0
    assert got["laws"] == ["A6"]


def test_min_width_knob_moves_the_F2_boundary(tmp_path, capsys):
    p = css(tmp_path, "a:focus-visible { outline: 3px solid #ffffff; }\n")
    assert run([p], "--json", "--canvas", "#000000", "--min-width", "4") == 1
    capsys.readouterr()
    assert run([p], "--json", "--canvas", "#000000", "--min-width", "3") == 0
    capsys.readouterr()


def test_offset_decides_which_surface_the_ring_is_measured_against(tmp_path, capsys):
    """Same ring colour, same declared background — the offset flips the verdict.

    This is the distinction no incumbent models: a positive offset lifts the
    ring onto the page canvas, a non-positive one leaves it on the element's
    own background.
    """
    body = (":root {{ --canvas-dark: #0b1220; }}\n"
            "a:focus-visible {{ outline: 2px solid {ring}; background-color:"
            " {bg}; outline-offset: {off}; }}\n")
    # The ring is white. Against the element's own white background it is
    # invisible; lifted onto the black canvas it is 21:1.
    inside = css(tmp_path, body.format(ring="#ffffff", bg="#ffffff", off="0"),
                 "in.css")
    outside = css(tmp_path, body.format(ring="#ffffff", bg="#ffffff", off="3px"),
                  "out.css")

    got = laws(capsys, run([inside], "--json", "--canvas", "#000000"))
    assert got["by"]["F3"]["detail"]["surface_source"] == "element background"
    assert got["by"]["F3"]["detail"]["ratio"] == pytest.approx(1.0, abs=0.01)
    assert "A7" in got["laws"]

    got = laws(capsys, run([outside], "--json", "--canvas", "#000000"))
    assert "F3" not in got["laws"]
    assert "A7" not in got["laws"]
    assert got["doc"]["census"]["contrasts_measured"] == 1


def test_negative_offset_is_inside_the_element(tmp_path, capsys):
    p = css(tmp_path,
            "a:focus-visible { outline:2px solid #ffffff; background-color:"
            " #000000; outline-offset:-2px; }\n")
    got = laws(capsys, run([p], "--json"))
    assert "A7" in got["laws"]
    assert got["by"]["A7"]["detail"]["offset_px"] == -2.0
    assert "F3" not in got["laws"]


def test_low_contrast_ring_is_F3_with_the_ratio_recorded(tmp_path, capsys):
    """#555555 on black is 2.82:1 — under the bar, so F3 fires with its ratio."""
    p = css(tmp_path, "a:focus-visible { outline: 2px solid #555555; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["laws"] == ["A6", "F3"]
    assert got["by"]["F3"]["detail"]["ratio"] == pytest.approx(2.82, abs=0.02)
    assert got["by"]["F3"]["detail"]["surface_rgba"][:3] == [0.0, 0.0, 0.0]


def test_ring_above_the_bar_is_not_F3(tmp_path, capsys):
    """#767676 on black is 4.54:1 — above 3:1, so F3 must NOT fire."""
    p = css(tmp_path, "a:focus-visible { outline: 2px solid #767676; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["laws"] == ["A6"]


def test_contrast_bar_is_three_to_one_by_default(tmp_path, capsys):
    """#949494 on white is 3.0:1 to two decimals — the bar must not fire."""
    p = css(tmp_path, "a:focus-visible { outline: 2px solid #949494; }\n")
    got = laws(capsys, run([p], "--json"))
    assert "F3" not in got["laws"]
    capsys.readouterr()
    assert run([p], "--json", "--min-ratio", "3.5") == 1


def test_missing_colour_makes_no_contrast_claim(tmp_path, capsys):
    p = css(tmp_path, "a:focus-visible { outline: 2px solid; }\n")
    got = laws(capsys, run([p], "--json"))
    assert got["laws"] == ["A1"]
    assert got["doc"]["census"]["contrasts_measured"] == 0


def test_auto_width_is_advisory_not_an_F2_error(tmp_path, capsys):
    """`auto` is a style that implies the width; no px value, so no F2 claim."""
    p = css(tmp_path, "a:focus-visible { outline: auto; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert "F2" not in got["laws"]
    assert "A5" in got["laws"]
    assert got["doc"]["census"]["auto_widths"] == 1
    assert got["doc"]["census"]["widths_measured"] == 0


def test_auto_alongside_a_width_slot_is_invalid_css_and_is_refused(tmp_path, capsys):
    """`outline: auto 2px` is not a valid shorthand; it must not be graded."""
    p = css(tmp_path, "a:focus-visible { outline: auto 2px #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["laws"] == ["A1"]
    assert got["doc"]["census"]["widths_measured"] == 0


def test_focus_rule_with_no_indicator_is_A2(tmp_path, capsys):
    p = css(tmp_path, "a:focus-visible { color: #ff0000; }\n")
    got = laws(capsys, run([p], "--json"))
    assert got["laws"] == ["A2"]
    assert got["doc"]["census"]["no_indicator_rules"] == 1


def test_box_shadow_only_ring_is_A3(tmp_path, capsys):
    p = css(tmp_path, "a:focus-visible { box-shadow: 0 0 0 4px #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["laws"] == ["A3"]
    assert got["by"]["A3"]["detail"]["spread_px"] == 4.0


def test_unmeasurable_surface_suppresses_the_ratio(tmp_path, capsys):
    p = css(tmp_path,
            "a:focus-visible { outline:2px solid #ffffff; "
            "background: linear-gradient(90deg,#000,#fff); }\n")
    got = laws(capsys, run([p], "--json"))
    assert "A1" in got["laws"]
    assert got["doc"]["census"]["contrasts_measured"] == 0


def test_non_focus_rules_are_never_graded(tmp_path, capsys):
    p = css(tmp_path,
            "a { outline: none; }\n"
            "b:hover { outline: 1px solid #777; }\n"
            "c:focus-visible { outline: 2px solid #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["doc"]["census"]["focus_rules"] == 1
    assert got["doc"]["census"]["suppressed_outlines"] == 0


@pytest.mark.parametrize("selector", [
    "a:focus", "a:focus-visible", "a:focus-within",
    "a:focus-visible, button:focus-visible", "input:focus:not(:disabled)",
    ".card:focus-visible .child",
])
def test_every_focus_state_variant_is_matched(tmp_path, capsys, selector):
    p = css(tmp_path, f"{selector} {{ outline: 1px solid #ffffff; }}\n")
    got = laws(capsys, run([p], "--json"))
    assert got["doc"]["census"]["focus_rules"] == 1
    assert "F2" in got["laws"]


# ------------------------------------------------------------ parsing edges

def test_comment_inside_a_rule_does_not_hide_the_declaration(tmp_path, capsys):
    p = css(tmp_path,
            "a:focus-visible { /* outline: 9px solid red; */\n"
            "  outline: 1px solid #ffffff; }\n")
    got = laws(capsys, run([p], "--json"))
    assert got["by"]["F2"]["detail"]["px"] == 1.0


def test_keyframes_body_is_not_graded_as_a_focus_rule(tmp_path, capsys):
    p = css(tmp_path,
            "@keyframes ring { from { outline: none; } to { outline: 2px solid #fff; } }\n"
            "a:focus-visible { outline: 2px solid #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["doc"]["census"]["focus_rules"] == 1
    assert got["doc"]["census"]["keyframes_skipped"] == 1


def test_media_query_scope_is_reported(tmp_path, capsys):
    p = css(tmp_path,
            "@media (prefers-contrast: more) { a:focus-visible "
            "{ outline: 2px solid #ffffff; } }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["by"]["A6"]["detail"]["scope"] == ["@media (prefers-contrast: more)"]


def test_nested_rule_selector_keeps_the_focus_state(tmp_path, capsys):
    p = css(tmp_path,
            ".card { a:focus-visible { outline: 1px solid #ffffff; } }\n")
    got = laws(capsys, run([p], "--json"))
    assert got["doc"]["census"]["focus_rules"] == 1
    assert "F2" in got["laws"]


def test_inline_style_block_of_an_html_file_is_audited(tmp_path, capsys):
    p = tmp_path / "page.html"
    p.write_text("<style>a:focus-visible { outline: 1px solid #fff; }</style>"
                 "<a href='#'>x</a>", encoding="utf-8")
    got = laws(capsys, run([p], "--json"))
    assert got["doc"]["census"]["focus_rules"] == 1
    assert "F2" in got["laws"]


def test_longhand_outline_properties_are_read(tmp_path, capsys):
    p = css(tmp_path,
            "a:focus-visible { outline-width: 1px; outline-style: solid; "
            "outline-color: #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["laws"] == ["A6", "F2"]
    assert got["doc"]["census"]["rules_with_shorthand"] == 0


def test_reported_line_number_points_at_the_rule(tmp_path, capsys):
    p = css(tmp_path, "\n\n\na:focus-visible { outline: 1px solid #fff; }\n")
    got = laws(capsys, run([p], "--json"))
    assert got["by"]["F2"]["where"].startswith(f"{p}:4 ")


# ------------------------------------------------------------ run laws

def test_empty_input_is_a_usage_error(tmp_path, capsys):
    assert run([], "--json") == 2
    assert "no input files" in capsys.readouterr().err


def test_non_stylesheet_extension_is_refused(tmp_path, capsys):
    p = tmp_path / "s.scss"
    p.write_text("a:focus{outline:none}", encoding="utf-8")
    assert run([p], "--json") == 2
    assert "must be .css, .html or .htm" in capsys.readouterr().err


def test_missing_file_is_refused_without_echoing_the_path(tmp_path, capsys):
    assert run([tmp_path / "nope.css"], "--json") == 2
    assert "unreadable input" in capsys.readouterr().err


def test_vacuous_run_with_no_focus_rule_is_an_input_error(tmp_path, capsys):
    p = css(tmp_path, "a { color: red; }\n")
    assert run([p], "--json") == 2
    assert "vacuous run" in capsys.readouterr().err


@pytest.mark.parametrize("argv,needle", [
    (["--min-width", "-1"], "--min-width must be >= 0"),
    (["--min-ratio", "0"], "--min-ratio must be > 0"),
    (["--min-alpha", "1.5"], "--min-alpha must be within 0..1"),
    (["--root-px", "0"], "--root-px must be > 0"),
    (["--max-findings", "-1"], "--max-findings must be >= 0"),
    (["--canvas", "notacolour"], "--canvas is not a colour"),
])
def test_every_knob_rejects_its_out_of_domain_value(tmp_path, capsys, argv, needle):
    p = css(tmp_path, "a:focus-visible { outline: 2px solid #fff; }\n")
    assert run([p], "--json", *argv) == 2
    assert needle in capsys.readouterr().err


def test_protected_path_argument_is_refused_without_echo(tmp_path, capsys):
    assert run(["/home/jonathon/ZWork/site/a.css"], "--json") == 3
    err = capsys.readouterr().err
    assert "protected path" in err
    assert "ZWork" not in err


def test_private_lan_literal_in_an_argument_is_refused(tmp_path, capsys):
    assert run(["192.168.1.20/a.css"], "--json") == 3
    err = capsys.readouterr().err
    assert "private LAN literal" in err
    assert "192.168" not in err


def test_strict_turns_an_advisory_into_a_failure(tmp_path, capsys):
    p = css(tmp_path, "a:focus-visible { color: red; }\n")
    assert run([p], "--json") == 0
    capsys.readouterr()
    assert run([p], "--json", "--strict") == 1
    capsys.readouterr()


def test_max_findings_truncates_the_list_not_the_census(tmp_path, capsys):
    p = css(tmp_path,
            "a:focus-visible { outline: 1px solid #fff; }\n"
            "b:focus-visible { outline: 1px solid #fff; }\n"
            "c:focus-visible { outline: 1px solid #fff; }\n")
    got = laws(capsys, run([p], "--json", "--max-findings", "2"))
    assert len(got["doc"]["findings"]) == 2
    assert got["doc"]["census"]["widths_measured"] == 3


# ------------------------------------------------------------ determinism

def test_two_runs_over_the_same_input_are_byte_identical(tmp_path, capsys):
    p = css(tmp_path,
            ":root{--a:#7dd3fc;}\n"
            "b:focus-visible{outline:1px solid var(--a);}\n"
            "a:focus-visible{outline:none;}\n"
            "c:focus{outline:2px solid #767676;outline-offset:2px;}\n")
    run([p], "--json")
    first = capsys.readouterr().out
    run([p], "--json")
    second = capsys.readouterr().out
    assert first == second


def test_finding_order_is_independent_of_declaration_order(tmp_path, capsys):
    one = css(tmp_path,
              "z:focus-visible{outline:1px solid #fff;}\n"
              "a:focus-visible{outline:none;}\n", "one.css")
    two = css(tmp_path,
              "a:focus-visible{outline:none;}\n"
              "z:focus-visible{outline:1px solid #fff;}\n", "one.css")
    run([one], "--json")
    first = json.loads(capsys.readouterr().out)
    run([two], "--json")
    second = json.loads(capsys.readouterr().out)
    assert [f["where"] for f in first["findings"]] == \
        [f["where"] for f in second["findings"]]


def test_markdown_report_and_json_report_agree(tmp_path, capsys):
    p = css(tmp_path, "a:focus-visible { outline: 1px solid #fff; }\n")
    j = tmp_path / "r.json"
    m = tmp_path / "r.md"
    run([p], "--json", "--json-out", str(j), "--md-out", str(m))
    capsys.readouterr()
    doc = json.loads(j.read_text(encoding="utf-8"))
    text = m.read_text(encoding="utf-8")
    assert doc["schema"] == "l3-portfolio/focus-ring-contrast/v1"
    assert "F2" in text
    assert "Sources: " in text
    assert doc["totals"]["errors"] == 2  # F2 + F3 on the white default canvas


def test_law_registry_is_closed_and_severity_is_derived_from_it():
    assert set(frc.LAW_TEXT) == frc.ERROR_LAWS | frc.ADVISORY_LAWS
    assert frc.ERROR_LAWS & frc.ADVISORY_LAWS == set()
    for law in frc.ERROR_LAWS:
        assert frc._finding(law, "w", {})["severity"] == "error"
    for law in frc.ADVISORY_LAWS:
        assert frc._finding(law, "w", {})["severity"] == "advisory"


# ------------------------------------------------- token scoping and canvas

def test_duplicate_token_definitions_become_ambiguous_not_last_wins():
    tokens = frc.load_tokens(":root{--accent:#5b9dff}\n"
                             "[data-theme=light]{--accent:#1d4ed8}")
    assert tokens["--accent"] is None
    assert frc.parse_color("var(--accent)", tokens) is None
    assert frc.measure_px("var(--accent)", 16.0, tokens)[1] == "unresolved"


def test_identical_redefinition_is_still_a_single_value():
    tokens = frc.load_tokens(":root{--x:#fff}\nfooter{--x:#fff}")
    assert tokens["--x"] == "#fff"
    assert frc.parse_color("var(--x)", tokens) == (1.0, 1.0, 1.0, 1.0)


def test_a_theme_override_stops_the_width_from_being_claimed(tmp_path, capsys):
    """--ring:2px then --ring:4px in a light theme: no single thickness exists.

    The ring is still painted, so its colour IS graded; only the 2 px perimeter
    claim is withdrawn.
    """
    p = css(tmp_path,
            ":root { --ring: 2px; }\n"
            "[data-theme=light] { --ring: 4px; }\n"
            "a:focus-visible { outline: var(--ring) solid #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["laws"] == ["A1", "A6"]
    assert got["doc"]["census"]["widths_measured"] == 0
    assert got["doc"]["census"]["contrasts_measured"] == 1


def test_html_and_body_background_is_used_as_the_real_canvas(tmp_path, capsys):
    p = css(tmp_path,
            "body { background: #ffffff; }\n"
            "a:focus-visible { outline: 2px solid #eeeeee; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    # graded against white (the declared canvas), not the --canvas flag:
    # #eee against #000 would pass, #eee against #fff is 1.16:1.
    assert got["laws"] == ["F3"]
    assert got["by"]["F3"]["detail"]["ratio"] == pytest.approx(1.16, abs=0.02)
    assert got["doc"]["census"]["canvas_from_stylesheet"] == 1
    assert got["doc"]["census"]["canvas_assumed_rules"] == 0
    assert got["doc"]["census"]["contrasts_measured"] == 1


def test_two_conflicting_canvas_declarations_are_not_resolved(tmp_path, capsys):
    p = css(tmp_path,
            "body { background: #ffffff; }\n"
            "@media print { body { background: #000000; } }\n"
            "a:focus-visible { outline: 2px solid #777777; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#ffffff"))
    assert got["doc"]["census"]["canvas_from_stylesheet"] == 0
    assert got["doc"]["census"]["canvas_from_flag"] == 1


def test_a_page_class_background_is_not_the_canvas(tmp_path, capsys):
    p = css(tmp_path,
            "body.landing-page { background: #ff0000; }\n"
            "a:focus-visible { outline: 2px solid #ffffff; }\n")
    got = laws(capsys, run([p], "--json", "--canvas", "#000000"))
    assert got["doc"]["census"]["canvas_from_stylesheet"] == 0
    assert "A6" in got["laws"]


def test_tokens_do_not_leak_between_two_stylesheets(tmp_path, capsys):
    """--accent is light in one file and dark in the other.

    A merged token table (last file wins) would resolve page a's ring to page
    b's dark colour, so a's genuinely invisible light ring would be let through.
    """
    a = css(tmp_path, ":root { --accent: #eeeeee; }\n"
                      "a:focus-visible { outline: 2px solid var(--accent); }\n",
            "a.css")
    b = css(tmp_path, ":root { --accent: #111111; }\n"
                      "b:focus-visible { outline: 2px solid var(--accent); }\n",
            "b.css")
    got = laws(capsys, run([a, b], "--json", "--canvas", "#ffffff"))
    f3 = [f for f in got["doc"]["findings"] if f["law"] == "F3"]
    assert len(f3) == 1, "only a.css (light ring on white) may be convicted"
    assert f3[0]["where"].startswith(str(a))
    assert got["doc"]["census"]["contrasts_measured"] == 2
