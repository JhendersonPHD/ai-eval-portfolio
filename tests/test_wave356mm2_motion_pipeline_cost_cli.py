"""Offline tests for motion_pipeline_cost_cli.py (mm2 W356).

Schema l3-portfolio/motion-pipeline-cost/v1. tmp_path fixtures only; no repo
trees are copied and no network is used.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import motion_pipeline_cost_cli as cli  # noqa: E402


def css(tmp_path: Path, text: str, name: str = "f.css") -> str:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def doc(tmp_path: Path, text: str, *extra: str, name: str = "f.css"):
    f = css(tmp_path, text, name)
    argv = [f, *extra, "--json"]
    import io
    import contextlib

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main(argv)
    return rc, json.loads(buf.getvalue())


def laws(d) -> list:
    return sorted({f["law"] for f in d["findings"]})


def first(d, law):
    return next(f for f in d["findings"] if f["law"] == law)


# ---------------------------------------------------------------- classification

@pytest.mark.parametrize("prop,cls", [
    ("transform", "COMPOSITOR"), ("opacity", "COMPOSITOR"),
    ("translate", "COMPOSITOR"), ("scale", "COMPOSITOR"), ("rotate", "COMPOSITOR"),
    ("color", "PAINT"), ("background-color", "PAINT"), ("box-shadow", "PAINT"),
    ("filter", "PAINT"), ("backdrop-filter", "PAINT"), ("clip-path", "PAINT"),
    ("width", "LAYOUT"), ("height", "LAYOUT"), ("top", "LAYOUT"), ("left", "LAYOUT"),
    ("font-size", "LAYOUT"), ("line-height", "LAYOUT"), ("gap", "LAYOUT"),
    ("margin-left", "LAYOUT"), ("padding-top", "LAYOUT"), ("border-width", "LAYOUT"),
    ("grid-template-columns", "LAYOUT"), ("flex-basis", "LAYOUT"),
    ("z-index", "UNCLASSIFIED"), ("display", "UNCLASSIFIED"),
])
def test_classify(prop, cls):
    assert cli.classify(prop) == cls


def test_classify_is_case_and_space_insensitive():
    assert cli.classify("  WIDTH  ") == "LAYOUT"
    assert cli.classify("Opacity") == "COMPOSITOR"


def test_unknown_property_is_never_convicted(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: z-index .3s; }\n")
    assert rc == 0
    assert d["findings"] == []
    assert d["census"]["unclassified_props"] == 1


# ---------------------------------------------------------------- M1 / M3

def test_m1_layout_transition(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: width .3s; }\n")
    assert rc == 1
    assert laws(d) == ["M1"]
    assert first(d, "M1")["prop"] == "width"


def test_m1_via_longhand_property_and_duration(tmp_path):
    rc, d = doc(tmp_path, ".a { transition-property: height; transition-duration: 300ms; }\n")
    assert rc == 1
    assert laws(d) == ["M1"]


def test_compositor_transition_is_clean(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: transform .3s, opacity .3s; }\n")
    assert rc == 0
    assert d["findings"] == []
    assert d["census"]["compositor_props"] == 2


def test_m3_transition_all_fires_at_any_duration(tmp_path):
    # W323 A3 needs duration > --warn-duration; this fires at 1ms.
    rc, d = doc(tmp_path, ".a { transition: all 1ms; }\n")
    assert rc == 1
    assert laws(d) == ["M3"]


def test_m3_transition_property_all(tmp_path):
    rc, d = doc(tmp_path, ".a { transition-property: all; transition-duration: .2s; }\n")
    assert rc == 1
    assert laws(d) == ["M3"]


def test_m3_not_fired_for_zero_duration(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: all 0s; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_zero_duration_layout_is_not_convicted(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: width 0s; }\n")
    assert rc == 0
    assert d["census"]["zero_duration_skipped"] >= 1


def test_property_without_duration_is_not_convicted(tmp_path):
    # W221 treats a bare transition-property as motion; cost needs a duration.
    rc, d = doc(tmp_path, ".a { transition-property: width; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_transition_none_is_clean(tmp_path):
    rc, d = doc(tmp_path, ".a { transition-property: none; transition-duration: .3s; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_shorthand_easing_tokens_are_not_properties(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: opacity .3s ease-in-out 50ms; }\n")
    assert rc == 0
    assert d["findings"] == []
    assert d["census"]["compositor_props"] == 1


def test_shorthand_cubic_bezier_is_not_a_property(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: opacity .3s cubic-bezier(.4,0,.2,1); }\n")
    assert rc == 0
    assert d["findings"] == []


def test_shorthand_steps_is_not_a_property(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: opacity .3s steps(4, end); }\n")
    assert rc == 0
    assert d["findings"] == []


def test_delays_are_not_properties(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: transform 0s 200ms; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_negative_delay_does_not_convict(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: transform .3s -100ms; }\n")
    assert rc == 0


def test_important_does_not_change_the_class(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: width .3s !important; }\n")
    assert rc == 1
    assert laws(d) == ["M1"]


def test_negative_duration_is_not_motion(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: width -1s; }\n")
    assert rc == 0
    assert d["findings"] == []


# ---------------------------------------------------------------- M2 keyframes

def test_m2_keyframes_layout_step(tmp_path):
    rc, d = doc(tmp_path, "@keyframes grow { to { width: 100%; } }\n"
                         ".a { animation: grow 1s; }\n")
    assert rc == 1
    assert laws(d) == ["M2"]
    assert first(d, "M2")["selector"] == "grow"


def test_m2_keyframes_from_step(tmp_path):
    rc, d = doc(tmp_path, "@keyframes slide { from { left: 0; } to { left: 10px; } }\n"
                         ".a { animation: slide 1s; }\n")
    assert rc == 1
    assert sum(1 for f in d["findings"] if f["law"] == "M2") == 2


def test_m2_keyframes_percent_step(tmp_path):
    rc, d = doc(tmp_path, "@keyframes slide { 0% { top: 0; } 50% { top: 5px; } }\n"
                         ".a { animation: slide 1s; }\n")
    assert rc == 1
    assert sum(1 for f in d["findings"] if f["law"] == "M2") == 2


def test_keyframes_compositor_only_is_clean(tmp_path):
    rc, d = doc(tmp_path, "@keyframes fade { from { opacity: 0; } to { opacity: 1; } }\n"
                         ".a { animation: fade 1s; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_keyframes_block_counted_once_per_name(tmp_path):
    rc, d = doc(tmp_path, "@keyframes a { to { width: 1px; } }\n"
                         "@keyframes b { to { width: 2px; } }\n"
                         ".x { animation: a 1s; }\n")
    assert d["census"]["keyframes_blocks"] == 2
    assert d["census"]["keyframe_steps"] == 2


def test_keyframes_line_number_points_at_the_step(tmp_path):
    text = "@keyframes grow {\n  from { opacity: 0; }\n  to { width: 10px; }\n}\n"
    rc, d = doc(tmp_path, text)
    assert rc == 1
    assert first(d, "M2")["line"] == 3


def test_keyframes_never_convict_the_rule_using_them(tmp_path):
    # the rule referencing the keyframe animates nothing by itself
    rc, d = doc(tmp_path, "@keyframes fade { to { opacity: 1; } }\n"
                         ".a { animation: fade 1s; }\n")
    assert rc == 0


def test_keyframes_paint_step_is_not_an_error(tmp_path):
    rc, d = doc(tmp_path, "@keyframes tint { to { background-color: red; } }\n"
                         ".a { animation: tint 1s; }\n")
    assert rc == 0
    assert d["findings"] == []


# ---------------------------------------------------------------- M4 reduce scope

def test_m4_reduce_scope_layout(tmp_path):
    rc, d = doc(tmp_path, "@media (prefers-reduced-motion: reduce) {\n"
                         "  .a { transition: height .2s; }\n}\n")
    assert rc == 1
    assert laws(d) == ["M4"]


def test_reduce_scope_compositor_is_clean(tmp_path):
    rc, d = doc(tmp_path, "@media (prefers-reduced-motion: reduce) {\n"
                         "  .a { transition: opacity .2s; }\n}\n")
    assert rc == 0
    assert d["findings"] == []


def test_reduce_scope_zero_duration_is_clean(tmp_path):
    rc, d = doc(tmp_path, "@media (prefers-reduced-motion: reduce) {\n"
                         "  .a { transition: height 0.01ms; }\n}\n")
    assert rc == 0
    assert d["findings"] == []


def test_no_preference_scope_is_not_a_reduce_scope(tmp_path):
    rc, d = doc(tmp_path, "@media (prefers-reduced-motion: no-preference) {\n"
                         "  .a { transition: width .2s; }\n}\n")
    assert rc == 1
    assert laws(d) == ["M1"]
    assert d["census"]["no_preference_scopes"] == 1


def test_webkit_legacy_reduce_query_counts(tmp_path):
    rc, d = doc(tmp_path, "@media (-webkit-prefers-reduced-motion: reduce) {\n"
                         "  .a { transition: height .2s; }\n}\n")
    assert rc == 1
    assert laws(d) == ["M4"]


def test_reduce_scope_in_media_list(tmp_path):
    rc, d = doc(tmp_path, "@media screen and (prefers-reduced-motion: reduce) {\n"
                         "  .a { transition: height .2s; }\n}\n")
    assert rc == 1
    assert laws(d) == ["M4"]


def test_reduce_scope_all_still_m3_not_m4(tmp_path):
    rc, d = doc(tmp_path, "@media (prefers-reduced-motion: reduce) {\n"
                         "  .a { transition: all .2s; }\n}\n")
    assert rc == 1
    assert laws(d) == ["M3"]


def test_nested_scope_keeps_the_reduce_band(tmp_path):
    rc, d = doc(tmp_path, "@media (prefers-reduced-motion: reduce) {\n"
                         "  @supports (display: grid) {\n"
                         "    .a { transition: height .2s; }\n  }\n}\n")
    assert rc == 1
    assert laws(d) == ["M4"]


def test_scope_string_is_reported(tmp_path):
    rc, d = doc(tmp_path, "@media (max-width: 600px) {\n  .a { transition: width .2s; }\n}\n")
    assert "max-width: 600px" in first(d, "M1")["scope"]


# ---------------------------------------------------------------- A1 paint

def test_a1_paint_property(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: color .2s; }\n")
    assert rc == 0
    assert laws(d) == ["A1"]


def test_a1_filter_is_paint_not_compositor(tmp_path):
    # filter is compositor-accelerated in some engines; conservative = PAINT
    rc, d = doc(tmp_path, ".a { transition: filter .2s; }\n")
    assert rc == 0
    assert laws(d) == ["A1"]


def test_a1_does_not_fire_without_duration(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: color; }\n")
    assert rc == 0
    assert d["findings"] == []


# ---------------------------------------------------------------- A2 / A4 will-change

def test_a2_will_change_layout(tmp_path):
    rc, d = doc(tmp_path, ".a { will-change: width; }\n")
    assert rc == 0
    assert laws(d) == ["A2"]


def test_a2_will_change_mixed(tmp_path):
    rc, d = doc(tmp_path, ".a { will-change: transform, top; }\n")
    assert rc == 0
    assert laws(d) == ["A2"]


def test_will_change_compositor_is_clean(tmp_path):
    rc, d = doc(tmp_path, ".a { will-change: transform, opacity; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_will_change_paint_is_clean(tmp_path):
    rc, d = doc(tmp_path, ".a { will-change: color; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_a4_will_change_sprawl(tmp_path):
    text = "".join(".s%d { will-change: transform; }\n" % i for i in range(4))
    rc, d = doc(tmp_path, text, "--max-will-change", "3")
    assert rc == 0
    assert laws(d) == ["A4"]
    assert d["census"]["max_will_change_selectors"] == 4


def test_a4_silent_at_the_threshold(tmp_path):
    text = "".join(".s%d { will-change: transform; }\n" % i for i in range(3))
    rc, d = doc(tmp_path, text, "--max-will-change", "3")
    assert d["findings"] == []


def test_will_change_census_counts_declarations(tmp_path):
    rc, d = doc(tmp_path, ".a { will-change: transform; }\n.b { will-change: opacity; }\n")
    assert d["census"]["will_change_decls"] == 2


# ---------------------------------------------------------------- A3 var()

def test_a3_var_property(tmp_path):
    rc, d = doc(tmp_path, ".a { transition-property: var(--p); transition-duration: .3s; }\n")
    assert rc == 0
    assert laws(d) == ["A3"]
    assert d["census"]["unresolved_props"] == 1


def test_a3_var_property_is_never_m1(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: var(--t) .3s; }\n")
    assert rc == 0
    assert "M1" not in laws(d)


# ---------------------------------------------------------------- parser

def test_comment_blanking_keeps_line_numbers(tmp_path):
    text = "/* a\n b */\n.x { transition: width .3s; }\n"
    rc, d = doc(tmp_path, text)
    assert first(d, "M1")["line"] == 3


def test_comment_inside_rule_is_ignored(tmp_path):
    rc, d = doc(tmp_path, ".a { /* transition: width 9s; */ transition: opacity .2s; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_brace_inside_a_string_does_not_break_parsing(tmp_path):
    rc, d = doc(tmp_path, '.a { content: "}"; transition: opacity .2s; }\n'
                         ".b { transition: width .2s; }\n")
    assert rc == 1
    assert first(d, "M1")["selector"] == ".b"


def test_custom_property_declarations_are_skipped(tmp_path):
    rc, d = doc(tmp_path, ":root { --t: width; }\n.a { transition: opacity .2s; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_at_font_face_body_is_not_a_rule(tmp_path):
    rc, d = doc(tmp_path, "@font-face { font-family: x; src: url(a.woff); }\n"
                         ".a { transition: opacity .2s; }\n")
    assert rc == 0
    assert d["findings"] == []


def test_selector_line_number_skips_leading_whitespace(tmp_path):
    text = "\n\n   .a { transition: width .3s; }\n"
    rc, d = doc(tmp_path, text)
    assert first(d, "M1")["line"] == 3


def test_multiple_declarations_in_one_rule(tmp_path):
    rc, d = doc(tmp_path, ".a { transition-property: width, height; "
                         "transition-duration: .3s; }\n")
    assert rc == 1
    assert sum(1 for f in d["findings"] if f["law"] == "M1") == 2


def test_duration_list_cycles_onto_every_property(tmp_path):
    # W323 A2 territory, but the cost law still sees both properties moving
    rc, d = doc(tmp_path, ".a { transition-property: width, height, top; "
                         "transition-duration: .3s; }\n")
    assert sum(1 for f in d["findings"] if f["law"] == "M1") == 3


# ---------------------------------------------------------------- html / io

def test_html_style_block_is_audited(tmp_path):
    f = tmp_path / "p.html"
    f.write_text("<style>.a { transition: width .3s; }</style>\n", encoding="utf-8")
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main([str(f), "--json"])
    assert rc == 1
    assert json.loads(buf.getvalue())["totals"]["errors"] == 1


def test_html_without_style_block_is_not_a_surface(tmp_path):
    f = tmp_path / "p.html"
    f.write_text("<p>no style here</p>\n", encoding="utf-8")
    assert cli.main([str(f)]) == 2


def test_missing_file_is_input_law(tmp_path):
    assert cli.main([str(tmp_path / "nope.css")]) == 2


def test_directory_argument_is_input_law(tmp_path):
    assert cli.main([str(tmp_path)]) == 2


def test_bad_extension_is_input_law(tmp_path):
    p = tmp_path / "f.txt"
    p.write_text(".a{}", encoding="utf-8")
    assert cli.main([str(p)]) == 2


def test_vacuous_run_is_input_law(tmp_path):
    assert cli.main([css(tmp_path, ".a { color: red; }\n")]) == 2


def test_negative_max_will_change_is_input_law(tmp_path):
    assert cli.main([css(tmp_path, ".a{transition:width .3s}"), "--max-will-change", "-1"]) == 2


def test_zero_max_findings_is_input_law(tmp_path):
    assert cli.main([css(tmp_path, ".a{transition:width .3s}"), "--max-findings", "0"]) == 2


def test_json_out_is_written(tmp_path):
    out = tmp_path / "o.json"
    rc = cli.main([css(tmp_path, ".a { transition: width .3s; }\n"), "--json-out", str(out)])
    assert rc == 1
    assert json.loads(out.read_text())["schema"] == cli.SCHEMA


def test_md_out_is_written(tmp_path):
    out = tmp_path / "o.md"
    rc = cli.main([css(tmp_path, ".a { transition: width .3s; }\n"), "--md-out", str(out)])
    assert rc == 1
    assert "Motion pipeline cost audit" in out.read_text()


def test_json_is_byte_deterministic(tmp_path):
    f = css(tmp_path, ".b { transition: height .3s; }\n.a { transition: width .3s; }\n")
    import io
    import contextlib
    outs = []
    for _ in range(2):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main([f, "--json"])
        outs.append(buf.getvalue())
    assert outs[0] == outs[1]


def test_max_findings_truncates_but_totals_do_not(tmp_path):
    text = "".join(".s%d { transition: width .3s; }\n" % i for i in range(10))
    rc, d = doc(tmp_path, text, "--max-findings", "3")
    assert len(d["findings"]) == 3
    assert d["findings_truncated"] == 7
    assert d["totals"]["errors"] == 10


def test_strict_promotes_advisories(tmp_path):
    f = css(tmp_path, ".a { transition: color .2s; }\n")
    assert cli.main([f]) == 0
    assert cli.main([f, "--strict"]) == 1


def test_findings_are_sorted(tmp_path):
    rc, d = doc(tmp_path, ".b { transition: height .3s; }\n.a { transition: width .3s; }\n")
    keys = [(f["file"], f["line"], f["law"]) for f in d["findings"]]
    assert keys == sorted(keys)


def test_law_text_covers_every_law(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: width .3s; }\n")
    assert set(d["law_text"]) == {"M1", "M2", "M3", "M4", "A1", "A2", "A3", "A4"}


# ---------------------------------------------------------------- boundary

def test_protected_path_is_refused_and_never_echoed(tmp_path, capsys):
    rc = cli.main(["/home/x/ZWork/a.css"])
    assert rc == 3
    assert "ZWork" not in capsys.readouterr().err


def test_private_literal_is_refused_and_never_echoed(tmp_path, capsys):
    lit = "10.0.0.1"
    rc = cli.main(["--max-will-change", lit])
    assert rc == 3
    assert lit not in capsys.readouterr().err


def test_boundary_beats_input_law(tmp_path):
    # a protected path that also does not exist still exits 3, not 2
    assert cli.main(["/x/Probate/none.css"]) == 3


# ---------------------------------------------------------------- census

def test_census_counts_property_classes(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: transform .3s, color .3s, width .3s; }\n")
    c = d["census"]
    assert c["compositor_props"] == 1
    assert c["paint_props"] == 1
    assert c["layout_props"] == 1


def test_census_files_and_rules(tmp_path):
    rc, d = doc(tmp_path, ".a { transition: opacity .2s; }\n.b { color: red; }\n")
    assert d["census"]["files"] == 1
    assert d["census"]["rules"] == 2
    assert d["census"]["motion_rules"] == 1
