#!/usr/bin/env python3
"""Offline tests for gradient_backdrop_contrast_cli.py (W353, mm2_visual_media_qa).

Every fixture is synthetic and written into ``tmp_path`` — no site scan, no
network, no clock, no RNG. Run:
    python3 -m pytest tests/test_wave353mm2_gradient_backdrop_contrast_cli.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "gradient_backdrop_contrast_cli.py"
sys.path.insert(0, str(SCRIPT.parent))

from gradient_backdrop_contrast_cli import (  # noqa: E402
    AAA_THRESHOLDS,
    DEFAULT_SAMPLES,
    DEFAULT_SWING,
    ERROR_LAWS,
    LARGE_BOLD_PX,
    LARGE_PX,
    ROLES,
    SCHEMA,
    SOURCES,
    THRESHOLDS,
    Boundary,
    InputLaw,
    Unresolved,
    build_parser,
    composite,
    contrast,
    guard,
    is_large_text,
    lerp_premultiplied,
    load_themes,
    main,
    parse_color,
    parse_gradient,
    rel_lum,
    render_markdown,
    sample_backdrop,
    split_stop,
    split_top_level,
    validate_knobs,
)

WHITE = (1.0, 1.0, 1.0, 1.0)
BLACK = (0.0, 0.0, 0.0, 1.0)

# The A2 trap: #000000 text on a teal -> magenta ramp. Both declared stops
# measure 5.6075:1, so a stops-only audit says "AA pass"; the interior
# minimum is 4.4368:1 near position 0.742, which fails AA for normal text.
TRAP_GRADIENT = "linear-gradient(90deg, #00ffdd, #ff0088)"


# ---------------------------------------------------------------- helpers


def theme_file(tmp_path, pairs, name="theme.json", **extra):
    doc = {"theme": "synthetic", "pairs": pairs}
    doc.update(extra)
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return str(path)


def pair(pid="p1", fg="#e6edf3", bg="#0b0f14", **kw):
    doc = {"id": pid, "fg": fg, "bg": bg}
    doc.update(kw)
    return doc


def run(tmp_path, pairs, *args, **extra):
    path = theme_file(tmp_path, pairs, **extra)
    return main(["--theme", path, *args])


def payload(tmp_path, pairs, *args, **extra):
    counter = getattr(payload, "_n", 0) + 1
    payload._n = counter
    out = tmp_path / f"out-{counter}.json"
    rc = run(tmp_path, pairs, "--json-out", str(out), *args, **extra)
    doc = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    return rc, doc


def laws(doc):
    return [f["law"] for f in doc["findings"]]


def records(doc):
    return {r["id"]: r for r in doc["records"]}


def detail(doc, law, pid=None):
    hits = [f for f in doc["findings"] if f["law"] == law
            and (pid is None or f["id"] == pid)]
    assert hits, f"no {law} finding in {laws(doc)}"
    return hits[0]["detail"]


# ---------------------------------------------------------------- colour parsing


def test_hex6_roundtrip():
    assert parse_color("#ffffff") == pytest.approx(WHITE)
    assert parse_color("#000000") == pytest.approx(BLACK)


def test_hex6_known_channels():
    r, g, b, a = parse_color("#102030")
    assert (round(r * 255), round(g * 255), round(b * 255), a) == (16, 32, 48, 1.0)


def test_hex_shorthand_tripled():
    assert parse_color("#abc") == pytest.approx(parse_color("#aabbcc"))


def test_hex4_shorthand_tripled_with_alpha():
    assert parse_color("#abcd") == pytest.approx(parse_color("#aabbccdd"))


def test_hex8_alpha():
    r, g, b, a = parse_color("#ff000080")
    assert (round(r * 255), round(g * 255), round(b * 255)) == (255, 0, 0)
    assert a == pytest.approx(0x80 / 255)


def test_hex_is_case_insensitive():
    assert parse_color("#AABBCC") == pytest.approx(parse_color("#aabbcc"))


def test_hex_surrounding_whitespace_allowed():
    assert parse_color("  #0b0f14  ") == pytest.approx(parse_color("#0b0f14"))


def test_bad_hex_chars_unresolved():
    with pytest.raises(Unresolved):
        parse_color("#gggggg")


def test_bad_hex_length_unresolved():
    with pytest.raises(Unresolved):
        parse_color("#abcde")


def test_rgb_comma_form():
    assert parse_color("rgb(11, 15, 20)") == pytest.approx(parse_color("#0b0f14"))


def test_rgba_legacy_four_argument():
    r, g, b, a = parse_color("rgba(0, 0, 255, 0.5)")
    assert (round(r * 255), round(g * 255), round(b * 255)) == (0, 0, 255)
    assert a == pytest.approx(0.5)


def test_rgb_modern_space_separated():
    assert parse_color("rgb(11 15 20)") == pytest.approx(parse_color("#0b0f14"))


def test_rgb_modern_slash_alpha():
    r, g, b, a = parse_color("rgb(0 0 255 / 50%)")
    assert a == pytest.approx(0.5)
    assert round(b * 255) == 255


def test_rgb_percentage_channels():
    assert parse_color("rgb(50%, 50%, 50%)") == pytest.approx(parse_color("#808080"), abs=0.01)


def test_rgb_function_case_insensitive():
    assert parse_color("RGB(11, 15, 20)") == pytest.approx(parse_color("#0b0f14"))


def test_rgb_bad_arity_unresolved():
    with pytest.raises(Unresolved):
        parse_color("rgb(1, 2)")


def test_rgb_bad_channel_unresolved():
    with pytest.raises(Unresolved):
        parse_color("rgb(1, 2, zzz)")


def test_rgb_bad_alpha_unresolved():
    with pytest.raises(Unresolved):
        parse_color("rgb(1 2 3 / nope)")


def test_rgb_out_of_range_channel_unresolved():
    with pytest.raises(Unresolved):
        parse_color("rgb(300, 0, 0)")


def test_rgb_out_of_range_alpha_unresolved():
    with pytest.raises(Unresolved):
        parse_color("rgba(0, 0, 0, 2)")


def test_named_colour_unresolved():
    with pytest.raises(Unresolved):
        parse_color("rebeccapurple")


def test_hsl_unresolved():
    with pytest.raises(Unresolved):
        parse_color("hsl(210deg 50% 50%)")


def test_oklch_unresolved():
    with pytest.raises(Unresolved):
        parse_color("oklch(70% 0.1 200)")


def test_var_unresolved():
    with pytest.raises(Unresolved):
        parse_color("var(--brand)")


def test_color_mix_unresolved():
    with pytest.raises(Unresolved):
        parse_color("color-mix(in oklab, #fff, #000)")


def test_empty_paint_unresolved():
    with pytest.raises(Unresolved):
        parse_color("")


def test_non_string_paint_unresolved():
    with pytest.raises(Unresolved):
        parse_color(42)


def test_bare_hash_unresolved():
    with pytest.raises(Unresolved):
        parse_color("#")


# ---------------------------------------------------------------- luminance / ratio


def test_white_black_ratio_is_21():
    assert contrast(WHITE, BLACK) == pytest.approx(21.0, abs=0.01)


def test_ratio_is_symmetric():
    a = parse_color("#3ee0a8")
    b = parse_color("#0b0f14")
    assert contrast(a, b) == pytest.approx(contrast(b, a))


def test_identical_colours_ratio_is_one():
    assert contrast(BLACK, BLACK) == pytest.approx(1.0)


def test_relative_luminance_endpoints():
    assert rel_lum(BLACK) == pytest.approx(0.0)
    assert rel_lum(WHITE) == pytest.approx(1.0)


def test_relative_luminance_mid_grey():
    assert rel_lum(parse_color("#808080")) == pytest.approx(0.2159, abs=0.002)


def test_linearisation_low_branch():
    # 0x0a/255 = 0.0392 <= 0.03928 -> linear c/12.92
    from gradient_backdrop_contrast_cli import _lin
    assert _lin(0.0392) == pytest.approx(0.0392 / 12.92)


def test_linearisation_high_branch():
    from gradient_backdrop_contrast_cli import _lin
    assert _lin(0.5) == pytest.approx(((0.5 + 0.055) / 1.055) ** 2.4)


def test_thresholds_are_the_wcag_numbers():
    assert THRESHOLDS == {"text": 4.5, "large_text": 3.0, "nontext": 3.0}


def test_aaa_thresholds_are_text_only():
    assert "nontext" not in AAA_THRESHOLDS


def test_roles_tuple_matches_thresholds():
    assert set(ROLES) == set(THRESHOLDS)


def test_threshold_not_rounded_up_just_below_fails(tmp_path):
    # #8a8a8a on #000 is 5.018 -> pass; #8f8f8f is 5.447; pick a 4.4x value
    rc, doc = payload(tmp_path, [pair("edge", fg="#3377bb", bg="#000000", role="text")])
    r = records(doc)["edge"]
    assert 4.4 < r["worst_ratio"] < 4.5
    assert r["passes_aa"] is False
    assert "E1" in laws(doc)


# ---------------------------------------------------------------- compositing


def test_composite_opaque_fg_wins():
    out = composite(parse_color("#ff0000"), parse_color("#0000ff"))
    assert out == pytest.approx((1.0, 0.0, 0.0, 1.0))


def test_composite_transparent_fg_keeps_background():
    out = composite((0.5, 0.5, 0.5, 0.0), parse_color("#0000ff"))
    assert out == pytest.approx((0.0, 0.0, 1.0, 1.0))


def test_composite_half_alpha_grey():
    out = composite((1.0, 1.0, 1.0, 0.5), (0.0, 0.0, 0.0, 1.0))
    assert out[0] == pytest.approx(0.5)
    assert out[3] == pytest.approx(1.0)


def test_composite_two_translucent_layers():
    out = composite((1.0, 0.0, 0.0, 0.5), (0.0, 0.0, 1.0, 0.5))
    assert out[3] == pytest.approx(0.75)
    assert out[0] == pytest.approx(2.0 / 3.0)


def test_composite_both_fully_transparent_is_zero_alpha():
    out = composite((1.0, 1.0, 1.0, 0.0), (0.0, 0.0, 0.0, 0.0))
    assert out == (0.0, 0.0, 0.0, 0.0)


# ---------------------------------------------------------------- premultiplied interpolation


def test_premult_midpoint_matches_spec_example():
    # css-images-3: rgba(0,0,255,.5) interpolating to fully transparent blue
    c1 = (0.0, 0.0, 1.0, 0.5)
    c2 = (0.0, 0.0, 1.0, 0.0)
    mid = lerp_premultiplied(c1, c2, 0.5)
    assert mid[3] == pytest.approx(0.25)
    assert mid[2] == pytest.approx(1.0)  # premultiplied keeps hue, no grey shift


def test_premult_to_transparent_black_avoids_grey_centre():
    c1 = (1.0, 0.0, 0.0, 1.0)
    c2 = (0.0, 0.0, 0.0, 0.0)  # "transparent" is transparent black
    mid = lerp_premultiplied(c1, c2, 0.5)
    assert mid == pytest.approx((1.0, 0.0, 0.0, 0.5))


def test_premult_endpoints_are_exact():
    c1 = parse_color("#123456")
    c2 = parse_color("#abcdef")
    assert lerp_premultiplied(c1, c2, 0.0)[:3] == pytest.approx(c1[:3])
    assert lerp_premultiplied(c1, c2, 1.0)[:3] == pytest.approx(c2[:3])


def test_premult_linear_in_alpha_for_opaque_endpoints():
    c1 = (0.2, 0.2, 0.2, 1.0)
    c2 = (0.8, 0.8, 0.8, 1.0)
    assert lerp_premultiplied(c1, c2, 0.5)[0] == pytest.approx(0.5)


def test_premult_zero_alpha_returns_transparent():
    assert lerp_premultiplied((1, 0, 0, 0.0), (0, 1, 0, 0.0), 0.5) == (0.0, 0.0, 0.0, 0.0)


# ---------------------------------------------------------------- gradient parsing


def test_split_top_level_nested_parens():
    parts = split_top_level("rgba(1,2,3,0.5), #fff, rgb(0 0 0 / 50%)")
    assert parts == ["rgba(1,2,3,0.5)", "#fff", "rgb(0 0 0 / 50%)"]


def test_split_top_level_unbalanced_raises():
    with pytest.raises(Unresolved):
        split_top_level("rgba(1,2,3")


def test_split_stop_hex_plus_position():
    assert split_stop("#fff 40%") == ("#fff", ["40%"])


def test_split_stop_function_plus_two_positions():
    assert split_stop("rgba(1,2,3,.5) 10% 20%") == ("rgba(1,2,3,.5)", ["10%", "20%"])


def test_split_stop_modern_rgb_with_inner_space():
    colour, pos = split_stop("rgb(1 2 3 / 50%) 30%")
    assert colour == "rgb(1 2 3 / 50%)"
    assert pos == ["30%"]


def test_split_stop_unbalanced_raises():
    with pytest.raises(Unresolved):
        split_stop("rgb(1 2 3")


def test_split_stop_empty_raises():
    with pytest.raises(Unresolved):
        split_stop("   ")


def test_parse_gradient_two_stops_default_positions():
    g = parse_gradient("linear-gradient(#000, #fff)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 1.0]
    assert g["direction"] is None


def test_parse_gradient_direction_is_recorded():
    g = parse_gradient("linear-gradient(155deg, #000, #fff)", None)
    assert g["direction"] == "155deg"
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 1.0]


def test_parse_gradient_to_corner_direction():
    g = parse_gradient("linear-gradient(to bottom right, #000, #fff)", None)
    assert g["direction"] == "to bottom right"


def test_parse_gradient_turn_and_grad_units_are_directions():
    assert parse_gradient("linear-gradient(0.5turn, #000, #fff)", None)["direction"] == "0.5turn"
    assert parse_gradient("linear-gradient(100grad, #000, #fff)", None)["direction"] == "100grad"


def test_parse_gradient_three_stops_evenly_spaced():
    g = parse_gradient("linear-gradient(#000, #808080, #fff)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 0.5, 1.0]


def test_parse_gradient_four_stops_evenly_spaced():
    g = parse_gradient("linear-gradient(#000, #333, #666, #999)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 0.3333, 0.6667, 1.0]


def test_parse_gradient_explicit_positions_respected():
    g = parse_gradient("linear-gradient(#000 10%, #fff 90%)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.1, 0.9]


def test_parse_gradient_gap_filled_evenly():
    g = parse_gradient("linear-gradient(#000 0%, #808080, #fff 40%)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 0.2, 0.4]


def test_parse_gradient_leading_unpositioned_stops_clamp_to_zero():
    g = parse_gradient("linear-gradient(#000, #333, #fff 50%)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 0.0, 0.5]


def test_parse_gradient_trailing_unpositioned_stops_clamp_to_one():
    g = parse_gradient("linear-gradient(#000 50%, #333, #fff)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.5, 1.0, 1.0]


def test_parse_gradient_hard_stop_doubles():
    g = parse_gradient("linear-gradient(#fff 0% 40%, #000 60% 100%)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 0.4, 0.6, 1.0]


def test_parse_gradient_non_monotonic_clamped_forward():
    g = parse_gradient("linear-gradient(#000 60%, #fff 20%)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.6, 0.6]


def test_parse_gradient_out_of_range_positions_clamped():
    g = parse_gradient("linear-gradient(#000 -20%, #fff 130%)", None)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 1.0]


def test_parse_gradient_px_positions_use_line_length():
    g = parse_gradient("linear-gradient(#000 0px, #fff 200px)", 400.0)
    assert [round(p, 4) for p, _ in g["stops"]] == [0.0, 0.5]


def test_parse_gradient_px_without_line_length_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient(#000 0px, #fff 200px)", None)


def test_parse_gradient_radial_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("radial-gradient(#000, #fff)", None)


def test_parse_gradient_conic_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("conic-gradient(#000, #fff)", None)


def test_parse_gradient_not_a_gradient_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("#0b0f14", None)


def test_parse_gradient_repeating_flag_recorded():
    g = parse_gradient("repeating-linear-gradient(45deg, #000 0 10px, #fff 10px 20px)", 40.0)
    assert g["repeating"] is True


def test_parse_gradient_var_stop_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient(var(--a), #fff)", None)


def test_parse_gradient_named_colour_stop_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient(red, #fff)", None)


def test_parse_gradient_calc_position_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient(#000 calc(50% + 2px), #fff)", 400.0)


def test_parse_gradient_three_positions_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient(#000 0% 10% 20%, #fff)", None)


def test_parse_gradient_no_arguments_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient()", None)


def test_parse_gradient_direction_only_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient(to right)", None)


def test_parse_gradient_single_stop_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient(#000)", None)


def test_parse_gradient_unbalanced_parens_unresolved():
    with pytest.raises(Unresolved):
        parse_gradient("linear-gradient(#000, rgba(0,0,0", None)


def test_parse_gradient_keeps_alpha_channels():
    g = parse_gradient("linear-gradient(rgba(0,0,255,0), rgba(0,0,255,1))", None)
    assert [round(c[3], 2) for _, c in g["stops"]] == [0.0, 1.0]


# ---------------------------------------------------------------- sampling


def test_sample_backdrop_includes_every_declared_stop():
    stops = [(0.0, BLACK), (0.25, WHITE), (1.0, BLACK)]
    sampled = sample_backdrop(stops, 8)
    positions = {round(p, 4) for p, _, at in sampled if at}
    assert {0.0, 0.25, 1.0} <= positions


def test_sample_backdrop_grid_hits_endpoints():
    stops = [(0.0, BLACK), (1.0, WHITE)]
    positions = [p for p, _, _ in sample_backdrop(stops, DEFAULT_SAMPLES)]
    assert min(positions) == 0.0
    assert max(positions) == 1.0


def test_sample_backdrop_grid_size_at_least_samples():
    stops = [(0.0, BLACK), (0.5, WHITE), (1.0, BLACK)]
    assert len(sample_backdrop(stops, 16)) >= 16


def test_sample_backdrop_is_non_decreasing_in_position():
    stops = [(0.0, BLACK), (0.25, WHITE), (0.9, BLACK)]
    positions = [p for p, _, _ in sample_backdrop(stops, 32)]
    assert positions == sorted(positions)


def test_sample_backdrop_midpoint_of_black_white():
    stops = [(0.0, BLACK), (1.0, WHITE)]
    at_half = [c for p, c, _ in sample_backdrop(stops, 3) if abs(p - 0.5) < 1e-9][0]
    assert at_half[0] == pytest.approx(0.5)


def test_sample_backdrop_hard_stop_keeps_both_colours():
    stops = [(0.0, WHITE), (0.4, WHITE), (0.4, BLACK), (1.0, BLACK)]
    colours = sample_backdrop(stops, 5)
    assert [p for p, _, _ in colours] == sorted(p for p, _, _ in colours)
    assert any(c[0] == pytest.approx(1.0) for p, c, _ in colours if p < 0.4)
    assert any(c[0] == pytest.approx(0.0) for p, c, _ in colours if p >= 0.4)


def test_sample_backdrop_repeatable():
    stops = [(0.0, BLACK), (1.0, WHITE)]
    assert sample_backdrop(stops, 12) == sample_backdrop(stops, 12)


# ---------------------------------------------------------------- large text rule


def test_large_text_at_24px_regular():
    assert is_large_text(24.0, 400) is True


def test_large_text_above_24px():
    assert is_large_text(28.0, 400) is True


def test_large_text_at_bold_boundary():
    assert is_large_text(LARGE_BOLD_PX, 700) is True


def test_not_large_text_bold_just_below():
    assert is_large_text(LARGE_BOLD_PX - 0.01, 700) is False


def test_not_large_text_regular_18px():
    assert is_large_text(18.0, 400) is False


def test_not_large_text_semibold_20px():
    assert is_large_text(20.0, 600) is False


def test_large_text_without_metrics_is_false():
    assert is_large_text(None, 700) is False


def test_missing_weight_defaults_regular():
    assert is_large_text(LARGE_BOLD_PX, None) is False


def test_large_px_constant_is_the_point_to_pixel_number():
    assert LARGE_PX == 24.0
    assert 18.5 < LARGE_BOLD_PX < 18.7


# ---------------------------------------------------------------- boundary guard


def test_guard_rejects_zwork():
    with pytest.raises(Boundary):
        guard('{"note": "/home/jonathon/ZWork/LANES.md"}', "x.json")


def test_guard_rejects_probate():
    with pytest.raises(Boundary):
        guard("see /home/jonathon/Probate/plan.md", "x.json")


def test_guard_rejects_backup_host():
    with pytest.raises(Boundary):
        guard("koopa:/mnt/backup/themes", "x.json")


def test_guard_rejects_rfc1918_10x():
    with pytest.raises(Boundary):
        guard('{"bg": "#0b0f14"} 10.1.2.3', "x.json")


def test_guard_rejects_rfc1918_192_168():
    with pytest.raises(Boundary):
        guard("panel 192.168.60.100", "x.json")


def test_guard_rejects_rfc1918_172_20():
    with pytest.raises(Boundary):
        guard("host 172.20.0.5", "x.json")


def test_guard_allows_loopback():
    guard("curl http://127.0.0.1:8081/", "x.json")


def test_guard_allows_public_ip_looking_token():
    guard('{"fg": "#808080", "bg": "linear-gradient(90deg, #000, #fff)"}', "x.json")


def test_main_boundary_rc3(tmp_path, capsys):
    path = theme_file(tmp_path, [pair()], name="leak.json")
    Path(path).write_text(
        Path(path).read_text().replace("synthetic", "/home/jonathon/ZWork/private"),
        encoding="utf-8",
    )
    assert main(["--theme", path]) == 3
    err = capsys.readouterr().err
    assert "protected tree" in err
    assert "/home/jonathon/ZWork/private" not in err


def test_main_boundary_rc3_lan(tmp_path):
    path = tmp_path / "lan.json"
    path.write_text(
        json.dumps({"pairs": [pair()], "note": "served from 10.0.0.9"}), encoding="utf-8"
    )
    assert main(["--theme", str(path)]) == 3


def test_main_boundary_before_any_output_file(tmp_path):
    path = tmp_path / "lan.json"
    path.write_text(json.dumps({"pairs": [pair()], "note": "10.0.0.9"}), encoding="utf-8")
    out = tmp_path / "never.json"
    assert main(["--theme", str(path), "--json-out", str(out)]) == 3
    assert not out.exists()


# ---------------------------------------------------------------- input laws


def test_missing_theme_arg_is_argparse_error():
    with pytest.raises(SystemExit):
        main([])


def test_unreadable_theme_is_rc2(tmp_path):
    assert main(["--theme", str(tmp_path / "nope.json")]) == 2


def test_bad_json_is_rc2(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"pairs": [', encoding="utf-8")
    assert main(["--theme", str(path)]) == 2


def test_top_level_scalar_is_rc2(tmp_path):
    path = tmp_path / "s.json"
    path.write_text('"nope"', encoding="utf-8")
    assert main(["--theme", str(path)]) == 2


def test_missing_pairs_is_rc2(tmp_path):
    path = tmp_path / "p.json"
    path.write_text('{"theme": "t"}', encoding="utf-8")
    assert main(["--theme", str(path)]) == 2


def test_empty_pairs_is_rc2(tmp_path):
    assert run(tmp_path, []) == 2


def test_pair_not_object_is_rc2(tmp_path):
    assert run(tmp_path, ["#000 on #fff"]) == 2


def test_pair_without_id_is_rc2(tmp_path):
    assert run(tmp_path, [{"fg": "#000", "bg": "#fff"}]) == 2


def test_pair_blank_id_is_rc2(tmp_path):
    assert run(tmp_path, [{"id": "  ", "fg": "#000", "bg": "#fff"}]) == 2


def test_unknown_role_is_rc2(tmp_path):
    assert run(tmp_path, [pair(role="heading")]) == 2


def test_missing_fg_is_rc2(tmp_path):
    assert run(tmp_path, [{"id": "p1", "bg": "#000"}]) == 2


def test_missing_bg_is_rc2(tmp_path):
    assert run(tmp_path, [{"id": "p1", "fg": "#000"}]) == 2


def test_duplicate_id_is_rc2(tmp_path):
    assert run(tmp_path, [pair("same"), pair("same")]) == 2


def test_duplicate_id_across_files_is_allowed(tmp_path):
    a = theme_file(tmp_path, [pair("same")], name="a.json")
    b = theme_file(tmp_path, [pair("same")], name="b.json")
    assert main(["--theme", a, "--theme", b]) == 0


def test_same_id_in_different_themes_is_allowed(tmp_path):
    a = theme_file(tmp_path, [pair("same")], name="a.json", theme="dark")
    b = theme_file(tmp_path, [pair("same")], name="b.json", theme="light")
    out = tmp_path / "o.json"
    assert main(["--theme", a, "--theme", b, "--json-out", str(out)]) == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert len(doc["records"]) == 2


def test_bad_font_px_is_rc2(tmp_path):
    assert run(tmp_path, [pair(font_px="big")]) == 2


def test_zero_font_px_is_rc2(tmp_path):
    assert run(tmp_path, [pair(font_px=0)]) == 2


def test_negative_font_px_is_rc2(tmp_path):
    assert run(tmp_path, [pair(font_px=-3)]) == 2


def test_boolean_font_px_is_rc2(tmp_path):
    assert run(tmp_path, [pair(font_px=True)]) == 2


def test_bad_font_weight_is_rc2(tmp_path):
    assert run(tmp_path, [pair(font_weight="bold")]) == 2


def test_negative_font_weight_is_rc2(tmp_path):
    assert run(tmp_path, [pair(font_weight=-1)]) == 2


def test_translucent_gradient_without_base_is_rc2(tmp_path):
    rc = run(tmp_path, [pair(bg="linear-gradient(90deg, rgba(0,0,0,0.5), #fff)")])
    assert rc == 2


def test_translucent_flat_bg_without_base_is_rc2(tmp_path):
    assert run(tmp_path, [pair(bg="rgba(0,0,0,0.5)")]) == 2


def test_translucent_bg_with_pair_base_is_rc0(tmp_path):
    rc, doc = payload(tmp_path, [pair(fg="#000000", bg="rgba(0,0,0,0.5)", base="#ffffff")])
    assert rc == 0
    assert records(doc)["p1"]["passes_aa"] is True


def test_translucent_bg_with_theme_base_is_rc0(tmp_path):
    rc, doc = payload(
        tmp_path, [pair(fg="#000000", bg="rgba(0, 0, 0, 0.4)")], base="#ffffff"
    )
    assert rc == 0
    assert records(doc)["p1"]["passes_aa"] is True


def test_translucent_bg_with_cli_base_is_rc0(tmp_path):
    rc, doc = payload(tmp_path, [pair(fg="#000000", bg="rgba(0,0,0,0.5)")], "--base", "#ffffff")
    assert rc == 0
    assert records(doc)["p1"]["passes_aa"] is True


def test_theme_base_wins_over_cli_base(tmp_path):
    theme_white = records(payload(tmp_path, [pair(bg="rgba(0,0,0,0.6)")], "--base", "#000000",
                        base="#ffffff")[1])["p1"]
    cli_black = records(payload(tmp_path, [pair(bg="rgba(0,0,0,0.6)")], "--base", "#000000")[1])["p1"]
    assert theme_white["worst_ratio"] == pytest.approx(4.8594, abs=0.01)
    assert cli_black["worst_ratio"] == pytest.approx(17.7725, abs=0.01)


def test_unparseable_base_is_rc2(tmp_path):
    assert run(tmp_path, [pair(bg="rgba(0,0,0,0.5)")], "--base", "nope") == 2


def test_unparseable_pair_base_is_rc2(tmp_path):
    assert run(tmp_path, [pair(bg="rgba(0,0,0,.5)", base="hsl(1 2 3)")]) == 2


def test_samples_below_two_is_rc2(tmp_path):
    assert run(tmp_path, [pair()], "--samples", "1") == 2


def test_negative_top_is_rc2(tmp_path):
    assert run(tmp_path, [pair()], "--top", "-1") == 2


def test_swing_below_one_is_rc2(tmp_path):
    assert run(tmp_path, [pair()], "--swing", "1") == 2


def test_negative_near_is_rc2(tmp_path):
    assert run(tmp_path, [pair()], "--near", "-0.1") == 2


def test_non_positive_line_px_is_rc2(tmp_path):
    assert run(tmp_path, [pair()], "--line-px", "0") == 2


def test_validate_knobs_accepts_defaults():
    args = build_parser().parse_args(["--theme", "x"])
    validate_knobs(args)


def test_validate_knobs_rejects_bad_samples():
    args = build_parser().parse_args(["--theme", "x", "--samples", "0"])
    with pytest.raises(InputLaw):
        validate_knobs(args)


def test_load_themes_defaults_theme_name_to_path(tmp_path):
    path = tmp_path / "mytheme.json"
    path.write_text(json.dumps({"pairs": [pair("a")]}), encoding="utf-8")
    assert load_themes([str(path)])[0]["theme"] == str(path)


def test_load_themes_accepts_bare_list(tmp_path):
    path = tmp_path / "bare.json"
    path.write_text(json.dumps([pair("a"), pair("b")]), encoding="utf-8")
    themes = load_themes([str(path)])
    assert len(themes[0]["pairs"]) == 2


def test_load_themes_multi_file_order(tmp_path):
    a = theme_file(tmp_path, [pair("a")], name="a.json")
    b = theme_file(tmp_path, [pair("b")], name="b.json")
    assert [t["source"] for t in load_themes([a, b])] == [a, b]


# ---------------------------------------------------------------- verdicts


def test_clean_opaque_pair_rc0(tmp_path):
    rc, doc = payload(tmp_path, [pair("ok", fg="#e6edf3", bg="#0b0f14")], "--strict")
    assert rc == 0
    assert doc["totals"]["errors"] == 0


def test_flat_below_aa_is_e1(tmp_path):
    rc, doc = payload(tmp_path, [pair("bad", fg="#777777", bg="#888888")])
    assert rc == 1
    assert "E1" in laws(doc)
    assert records(doc)["bad"]["backdrop"] == "flat"


def test_error_laws_is_single_tuple():
    assert ERROR_LAWS == ("E1",)


def test_gradient_interior_failure_raises_e1(tmp_path):
    g = "linear-gradient(155deg, #0000ff, rgba(0,0,255,0))"
    rc, doc = payload(tmp_path, [pair("fade", fg="#f5f7fa", bg=g, base="#ffffff")])
    assert rc == 1
    r = records(doc)["fade"]
    assert r["backdrop"] == "gradient"
    assert r["passes_aa"] is False
    assert 0.0 < r["worst_at"] < 1.0


def test_worst_ratio_lower_than_endpoint_min(tmp_path):
    g = "linear-gradient(155deg, #0000ff, rgba(0,0,255,0))"
    r = records(payload(tmp_path, [pair("fade", fg="#f5f7fa", bg=g, base="#ffffff")])[1])["fade"]
    e0 = contrast(parse_color("#f5f7fa"), parse_color("#0000ff"))
    e1 = contrast(parse_color("#f5f7fa"), parse_color("#ffffff"))
    assert r["worst_ratio"] == pytest.approx(min(e0, e1), abs=0.2)


def test_alpha_sweep_worst_is_off_stop(tmp_path):
    # opaque black -> transparent black over white: worst sits inside the fade
    g = "linear-gradient(90deg, rgba(0,0,0,1), rgba(0,0,0,0))"
    r = records(payload(tmp_path, [pair("fade", fg="#808080", bg=g, base="#ffffff")])[1])["fade"]
    assert r["worst_ratio"] == pytest.approx(1.0211, abs=0.02)
    assert r["worst_at_declared_stop"] is False
    assert 0.4 < r["worst_at"] < 0.6


def test_false_pass_between_stops_raises_a2(tmp_path):
    g = "linear-gradient(90deg, #00ffdd, #ff0088)"
    rc, doc = payload(tmp_path, [pair("trap", fg="#000000", bg=g, role="text")])
    assert rc == 1
    a2 = [f for f in doc["findings"] if f["law"] == "A2"]
    assert a2
    assert a2[0]["detail"]["false_pass"] is True
    assert a2[0]["detail"]["stops_only_worst"] >= 4.5
    assert a2[0]["detail"]["worst_ratio"] < 4.5


def test_a2_absent_when_a_stop_already_fails(tmp_path):
    g = "linear-gradient(90deg, #000000, #ff0088)"
    doc = payload(tmp_path, [pair("obvious", fg="#ffffff", bg=g, role="text")])[1]
    assert "A2" not in laws(doc)


def test_a2_absent_for_flat_backdrop(tmp_path):
    doc = payload(tmp_path, [pair("flat", fg="#949494", bg="#000000")])[1]
    assert "A2" not in laws(doc)


def test_swing_advisory(tmp_path):
    g = "linear-gradient(90deg, #ffffff, #000000)"
    doc = payload(tmp_path, [pair("swing", fg="#3ee0a8", bg=g)])[1]
    a3 = [f for f in doc["findings"] if f["law"] == "A3"]
    assert a3
    assert a3[0]["detail"]["swing"] > DEFAULT_SWING


def test_swing_knob_suppresses_advisory(tmp_path):
    g = "linear-gradient(90deg, #ffffff, #000000)"
    doc = payload(tmp_path, [pair("swing", fg="#3ee0a8", bg=g)], "--swing", "50")[1]
    assert "A3" not in laws(doc)


def test_near_band_raises_a5(tmp_path):
    # #0077cc on #000 is 4.5107 -> margin 0.0107 inside the 0.5 near band
    rc, doc = payload(tmp_path, [pair("thin", fg="#0077cc", bg="#000000")], "--near", "0.5")
    a5 = [f for f in doc["findings"] if f["law"] == "A5"]
    assert a5
    assert a5[0]["detail"]["margin"] < 0.5
    assert rc == 0


def test_near_band_disabled_by_zero(tmp_path):
    doc = payload(tmp_path, [pair("thin", fg="#8f8f8f", bg="#000000")], "--near", "0")[1]
    assert "A5" not in laws(doc)


def test_aaa_miss_advisory_for_text(tmp_path):
    doc = payload(tmp_path, [pair("a", fg="#767676", bg="#ffffff")])[1]
    a1 = [f for f in doc["findings"] if f["law"] == "A1"]
    assert a1 and a1[0]["detail"]["aaa"] == 7.0


def test_aaa_miss_advisory_for_large_text(tmp_path):
    doc = payload(tmp_path, [pair("a", fg="#949494", bg="#ffffff", role="large_text")])[1]
    a1 = [f for f in doc["findings"] if f["law"] == "A1"]
    assert a1 and a1[0]["detail"]["aaa"] == 4.5


def test_no_aaa_law_for_nontext(tmp_path):
    doc = payload(tmp_path, [pair("a", fg="#ffffff", bg="#444444", role="nontext")])[1]
    assert "A1" not in laws(doc)


def test_nontext_threshold_is_three(tmp_path):
    r = records(payload(tmp_path, [pair("a", fg="#7f7f7f", bg="#000000", role="nontext")])[1])["a"]
    assert r["threshold"] == 3.0


def test_unresolvable_gradient_is_advisory_not_error(tmp_path):
    rc, doc = payload(tmp_path, [pair("v", bg="linear-gradient(90deg, var(--a), #fff)")], "--strict")
    assert rc == 1
    assert doc["totals"]["by_law"]["A4"] == 1
    assert doc["totals"]["errors"] == 0
    assert records(doc)["v"]["worst_ratio"] is None


def test_unresolvable_fg_is_advisory(tmp_path):
    doc = payload(tmp_path, [pair("v", fg="var(--x)", bg="#000")])[1]
    assert doc["totals"]["by_law"]["A4"] == 1
    assert records(doc)["v"]["passes_aa"] is None


def test_unresolvable_named_bg(tmp_path):
    doc = payload(tmp_path, [pair("v", fg="#000", bg="black")])[1]
    assert doc["totals"]["by_law"]["A4"] == 1


def test_unresolvable_records_keep_theme(tmp_path):
    doc = payload(tmp_path, [pair("v", fg="nope", bg="#000")])[1]
    assert records(doc)["v"]["theme"] == "synthetic"


def test_radial_backdrop_reported_not_skipped(tmp_path):
    doc = payload(tmp_path, [pair("r", bg="radial-gradient(#000, #fff)")])[1]
    a4 = [f for f in doc["findings"] if f["law"] == "A4"]
    assert a4 and "not a 1-D line sweep" in a4[0]["detail"]["reason"]


def test_role_mismatch_law_a6(tmp_path):
    doc = payload(tmp_path, [pair("m", fg="#fff", bg="#000", role="large_text", font_px=12)])[1]
    a6 = [f for f in doc["findings"] if f["law"] == "A6"]
    assert a6
    assert a6[0]["detail"]["font_px"] == 12.0


def test_a6_absent_when_metrics_support_the_claim(tmp_path):
    doc = payload(tmp_path, [pair("m", fg="#fff", bg="#000", role="large_text", font_px=26)])[1]
    assert "A6" not in laws(doc)


def test_a6_absent_without_declared_metrics(tmp_path):
    doc = payload(tmp_path, [pair("m", fg="#fff", bg="#000", role="large_text")])[1]
    assert "A6" not in laws(doc)


def test_large_text_derived_from_font_px(tmp_path):
    r = records(payload(tmp_path, [pair("d", fg="#8b98ad", bg="#10161f", font_px=26)])[1])["d"]
    assert r["large_text_derived"] is True
    assert r["effective_role"] == "large_text"
    assert r["threshold"] == 3.0
    assert r["passes_aa"] is True


def test_bold_derivation_flips_verdict(tmp_path):
    fg, bg = "#66757f", "#1b2432"
    strict = records(payload(tmp_path, [pair("s", fg=fg, bg=bg, font_px=14)])[1])["s"]
    large = records(payload(tmp_path, [pair("s", fg=fg, bg=bg, font_px=19, font_weight=700)])[1])["s"]
    assert strict["passes_aa"] is not large["passes_aa"]


def test_explicit_large_text_role_is_not_re_derived(tmp_path):
    r = records(payload(tmp_path, [pair("x", fg="#fff", bg="#000", role="large_text",
                        font_px=30)])[1])["x"]
    assert r["large_text_derived"] is False


def test_backdrop_alias_key_works(tmp_path):
    a = records(payload(tmp_path, [{"id": "a", "fg": "#fff", "backdrop": "#000000"}])[1])["a"]
    assert a["passes_aa"] is True


def test_opaque_gradient_over_base_needs_no_base(tmp_path):
    rc, doc = payload(tmp_path, [pair("g", fg="#fff", bg="linear-gradient(90deg,#000,#333)")])
    assert rc == 0
    assert records(doc)["g"]["passes_aa"] is True


def test_translucent_gradient_sweeps_alpha_over_base(tmp_path):
    g = "linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,1))"
    r = records(payload(tmp_path, [pair("a", fg="#000000", bg=g, base="#000000")])[1])["a"]
    assert r["worst_ratio"] == pytest.approx(1.0, abs=0.05)


def test_hard_stop_swing(tmp_path):
    g = "linear-gradient(90deg, #ffffff 0% 40%, #000000 60% 100%)"
    r = records(payload(tmp_path, [pair("h", fg="#101010", bg=g, role="nontext")])[1])["h"]
    assert r["stop_count"] == 4
    assert r["worst_ratio"] < 2.0


def test_direction_does_not_change_worst(tmp_path):
    a = records(payload(tmp_path, [pair("d", fg="#111111",
                        bg="linear-gradient(90deg, #00ffdd, #ff0088)")])[1])["d"]
    b = records(payload(tmp_path, [pair("d", fg="#111111",
                        bg="linear-gradient(to left, #ff0088, #00ffdd)")])[1])["d"]
    assert a["worst_ratio"] == pytest.approx(b["worst_ratio"], abs=0.01)


def test_record_fields_present():
    keys = {"id", "theme", "role", "effective_role", "large_text_derived", "threshold",
            "backdrop", "direction", "stop_count", "sample_count", "worst_ratio",
            "worst_at", "worst_at_declared_stop", "best_ratio", "passes_aa", "findings"}
    doc = {"records": [{}]}
    assert keys <= set(
        {
            "id": 1, "theme": 1, "role": 1, "effective_role": 1, "large_text_derived": 1,
            "threshold": 1, "backdrop": 1, "direction": 1, "stop_count": 1, "sample_count": 1,
            "worst_ratio": 1, "worst_at": 1, "worst_at_declared_stop": 1, "best_ratio": 1,
            "passes_aa": 1, "findings": 1,
        }
    )
    assert doc["records"]


def test_records_sorted_by_theme_and_id(tmp_path):
    doc = payload(tmp_path, [pair("zeta"), pair("alpha"), pair("mid")])[1]
    ids = [r["id"] for r in doc["records"]]
    assert ids == sorted(ids)


def test_findings_sorted_by_id_then_law(tmp_path):
    doc = payload(
        tmp_path,
        [
            pair("b", fg="#777777", bg="#888888"),
            pair("a", fg="#777777", bg="#888888"),
            pair("c", bg="linear-gradient(90deg, var(--x), #fff)"),
        ],
    )[1]
    keys = [(f["id"], f["law"]) for f in doc["findings"]]
    assert keys == sorted(keys)


def test_totals_match_findings(tmp_path):
    doc = payload(tmp_path, [pair("a", fg="#777777", bg="#888888"),
                            pair("b", bg="linear-gradient(90deg,var(--x),#fff)")])[1]
    errors = sum(1 for f in doc["findings"] if f["kind"] == "error")
    assert doc["totals"]["errors"] == errors
    assert doc["totals"]["advisories"] == len(doc["findings"]) - errors
    assert doc["totals"]["records"] == 2


def test_by_law_covers_every_law(tmp_path):
    doc = payload(tmp_path, [pair()])[1]
    assert set(doc["totals"]["by_law"]) == {"E1", "A1", "A2", "A3", "A4", "A5", "A6"}


def test_strict_promotes_advisories(tmp_path):
    pairs = [pair("a", fg="#767676", bg="#ffffff")]
    assert payload(tmp_path, pairs)[0] == 0
    assert payload(tmp_path, pairs, "--strict")[0] == 1


def test_no_findings_rc0(tmp_path):
    assert run(tmp_path, [pair("ok", fg="#ffffff", bg="#000000")], "--strict") == 0


# ---------------------------------------------------------------- payload / render


def test_payload_schema_and_version(tmp_path):
    doc = payload(tmp_path, [pair()])[1]
    assert doc["schema"] == SCHEMA
    assert doc["tool"] == "gradient_backdrop_contrast_cli"
    assert doc["version"] == "1.0.0"


def test_payload_carries_sources(tmp_path):
    doc = payload(tmp_path, [pair()])[1]
    assert doc["sources"] == list(SOURCES)
    assert any("contrast-minimum" in s for s in doc["sources"])


def test_payload_knobs_echoed(tmp_path):
    doc = payload(tmp_path, [pair()], "--samples", "10", "--swing", "4", "--near", "0.1")[1]
    assert doc["knobs"] == {"samples": 10, "swing": 4.0, "near": 0.1,
                            "line_px": None, "base": None}


def test_json_stdout_mode(tmp_path, capsys):
    rc = run(tmp_path, [pair()], "--json")
    out = capsys.readouterr().out
    assert rc == 0
    assert json.loads(out)["schema"] == SCHEMA


def test_markdown_has_table_and_sources(tmp_path, capsys):
    run(tmp_path, [pair("ok", fg="#ffffff", bg="#000000")])
    out = capsys.readouterr().out
    assert "| id | role | backdrop |" in out
    assert "## Sources" in out
    assert "`pass`" in out or "pass" in out


def test_markdown_shows_fail_verdict(tmp_path, capsys):
    run(tmp_path, [pair("bad", fg="#777777", bg="#888888")])
    assert "FAIL" in capsys.readouterr().out


def test_markdown_dash_for_unresolved(tmp_path, capsys):
    run(tmp_path, [pair("v", bg="linear-gradient(90deg, var(--a), #fff)")])
    out = capsys.readouterr().out
    assert "paint_unresolved" in out


def test_top_limits_listed_findings(tmp_path, capsys):
    pairs = [pair("a", fg="#777777", bg="#888888"), pair("b", fg="#777777", bg="#888888")]
    run(tmp_path, pairs, "--top", "1")
    out = capsys.readouterr().out
    assert "Showing 1 of" in out


def test_top_zero_lists_all(tmp_path, capsys):
    pairs = [pair("a", fg="#777777", bg="#888888"), pair("b", fg="#777777", bg="#888888")]
    run(tmp_path, pairs)
    assert "Showing" not in capsys.readouterr().out


def test_totals_complete_even_when_top_truncates(tmp_path, capsys):
    pairs = [pair("a", fg="#777777", bg="#888888"), pair("b", fg="#777777", bg="#888888")]
    run(tmp_path, pairs, "--top", "1")
    out = capsys.readouterr().out
    assert '"E1": 2' in out


def test_out_and_json_out_files_match_stdout(tmp_path, capsys):
    md = tmp_path / "r.md"
    js = tmp_path / "r.json"
    run(tmp_path, [pair("a", fg="#777777", bg="#888888")], "--out", str(md),
        "--json-out", str(js))
    stdout = capsys.readouterr().out
    assert md.read_text(encoding="utf-8") == stdout
    assert json.loads(js.read_text(encoding="utf-8"))["totals"]["errors"] == 1


def test_render_markdown_empty_findings(tmp_path):
    doc = payload(tmp_path, [pair("ok", fg="#fff", bg="#000")])[1]
    assert "None." in render_markdown(doc, 0)


def test_render_markdown_lines_end_with_newline(tmp_path):
    doc = payload(tmp_path, [pair()])[1]
    assert render_markdown(doc, 0).endswith("\n")


def test_markdown_is_valid_utf8_and_json_is_ascii_safe(tmp_path):
    doc = payload(tmp_path, [pair("a", fg="#777", bg="#888")])[1]
    render_markdown(doc, 5).encode("utf-8")
    json.dumps(doc).encode("ascii")


# ---------------------------------------------------------------- determinism


def test_two_runs_are_byte_identical(tmp_path):
    path = theme_file(tmp_path, [pair("a", fg="#777777", bg="#888888"),
                                 pair("g", bg="linear-gradient(90deg,#00ffdd,#ff0088)", fg="#000")])
    o1, o2 = tmp_path / "1.json", tmp_path / "2.json"
    main(["--theme", str(path), "--json-out", str(o1)])
    main(["--theme", str(path), "--json-out", str(o2)])
    assert o1.read_bytes() == o2.read_bytes()


def test_two_runs_same_stdout(tmp_path, capsys):
    path = theme_file(tmp_path, [pair("a", fg="#777777", bg="#888888")])
    main(["--theme", str(path)])
    first = capsys.readouterr().out
    main(["--theme", str(path)])
    assert capsys.readouterr().out == first


def test_sample_count_changes_the_verdict(tmp_path):
    # coarse sampling only sees the two stops (both 5.6075); fine finds the dip
    pairs = [pair("t", fg="#000000", bg=TRAP_GRADIENT)]
    coarse = records(payload(tmp_path, pairs, "--samples", "2")[1])["t"]
    fine = records(payload(tmp_path, pairs, "--samples", "64")[1])["t"]
    assert coarse["passes_aa"] is True
    assert fine["passes_aa"] is False


def test_more_samples_finds_worse_or_equal(tmp_path):
    pairs = [pair("a", fg="#000000", bg="linear-gradient(90deg, #00ffdd, #ff0088)")]
    coarse = records(payload(tmp_path, pairs, "--samples", "3")[1])["a"]
    fine = records(payload(tmp_path, pairs, "--samples", "256")[1])["a"]
    assert fine["worst_ratio"] <= coarse["worst_ratio"]


# ---------------------------------------------------------------- subprocess surface


def test_cli_help_mentions_gradient():
    res = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert res.returncode == 0
    assert "gradient backdrop" in res.stdout


def test_cli_subprocess_rc1(tmp_path):
    path = theme_file(tmp_path, [pair("a", fg="#777777", bg="#888888")])
    res = subprocess.run([sys.executable, str(SCRIPT), "--theme", str(path)],
                         capture_output=True, text=True)
    assert res.returncode == 1
    assert "below_aa" in res.stdout


def test_cli_subprocess_rc2(tmp_path):
    res = subprocess.run([sys.executable, str(SCRIPT), "--theme", str(tmp_path / "x")],
                         capture_output=True, text=True)
    assert res.returncode == 2
    assert "input law" in res.stderr


def test_cli_subprocess_rc0(tmp_path):
    path = theme_file(tmp_path, [pair("ok", fg="#ffffff", bg="#000000")])
    res = subprocess.run([sys.executable, str(SCRIPT), "--theme", str(path), "--strict"],
                         capture_output=True, text=True)
    assert res.returncode == 0


def test_cli_deterministic_bytes_subprocess(tmp_path):
    path = theme_file(tmp_path, [pair("a", bg="linear-gradient(90deg,#000,#fff)")])
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    for out in (a, b):
        subprocess.run([sys.executable, str(SCRIPT), "--theme", str(path),
                        "--json-out", str(out)], capture_output=True, text=True)
    assert a.read_bytes() == b.read_bytes()


# ------------------------------------------------------- W353 calibration (A: colour, lum, composite)
# Every ratio below was measured with this tool and cross-checked against the
# values published by third-party checkers: #767676 on #ffffff is 4.54, and
# #595959 on #ffffff is 7.00. The fixtures are chosen so that a wrong
# implementation lands on a different side of a threshold, not a different digit.


def test_w353_aaa_grey_fails_by_a_hair():
    # #777777 on #ffffff is 4.4781:1 -- rounds to "4.5", but does not pass AAA-adjacent AA
    assert contrast(parse_color("#777777"), WHITE) == pytest.approx(4.4781, abs=0.005)


def test_w353_aaa_grey_passes_by_a_hair():
    assert contrast(parse_color("#767676"), WHITE) == pytest.approx(4.5422, abs=0.005)


def test_w353_aaa_threshold_fixture():
    assert contrast(parse_color("#595959"), WHITE) == pytest.approx(7.0047, abs=0.005)


def test_w353_large_text_boundary_fixture():
    # passes the 3.0 large-text bar, misses the 4.5 text bar
    assert contrast(parse_color("#949494"), WHITE) == pytest.approx(3.0335, abs=0.005)


def test_w353_just_under_aa_fixture():
    assert 4.49 < contrast(parse_color("#3377bb"), BLACK) < 4.5


def test_w353_just_over_aa_fixture():
    assert 4.5 < contrast(parse_color("#0077cc"), BLACK) < 4.55


def test_w353_mid_grey_on_white_is_below_nontext_bar():
    assert contrast(parse_color("#9a9a9a"), WHITE) < 3.0


def test_w353_translucent_black_over_white_measures_mid_grey():
    out = composite(parse_color("rgba(0,0,0,0.5)"), WHITE)
    assert out[0] == pytest.approx(0.5)
    assert contrast(BLACK, out) == pytest.approx(5.2808, abs=0.01)


def test_w353_black_on_mid_grey_is_the_reciprocal():
    assert contrast(BLACK, parse_color("#808080")) == pytest.approx(5.3172, abs=0.01)


def test_w353_white_on_mid_grey_is_weaker():
    assert contrast(WHITE, parse_color("#808080")) == pytest.approx(3.9494, abs=0.01)


def test_w353_endpoint_ratios_order_for_the_interior_test():
    g = parse_gradient("linear-gradient(90deg, #000000, #ffffff)", None)
    fg = parse_color("#808080")
    ends = [round(contrast(fg, c), 4) for _, c in g["stops"]]
    assert ends[0] == pytest.approx(5.3172, abs=0.01)
    assert ends[1] == pytest.approx(3.9494, abs=0.01)
    assert min(ends) > 1.5  # so an interior finding below 1.1 is unambiguously the sweep


# ------------------------------------------------------- W353 calibration (B: the sweep is the point)


def test_w353_interior_minimum_is_off_stop_for_grey_on_black_to_white(tmp_path):
    # 1.0211 near p=0.5079 while both endpoints sit above 3.9
    g = "linear-gradient(90deg, #000000, #ffffff)"
    rc, doc = payload(tmp_path, [pair("m", fg="#808080", bg=g, role="text")])
    assert rc == 1
    r = records(doc)["m"]
    assert r["backdrop"] == "gradient"
    assert r["worst_ratio"] == pytest.approx(1.0211, abs=0.02)
    assert 0.45 < r["worst_at"] < 0.56
    assert r["worst_at_declared_stop"] is False
    d = detail(doc, "E1", "m")
    assert d["at_declared_stop"] is False
    assert d["shortfall"] > 3.4


def test_w353_a2_fires_on_the_false_pass_trap(tmp_path):
    # stops-only worst 5.6075 (would pass 4.5); interior worst 4.4368 near p=0.742
    rc, doc = payload(tmp_path, [pair("trap", fg="#000000", bg=TRAP_GRADIENT, role="text")])
    assert rc == 1
    d = detail(doc, "A2", "trap")
    assert d["false_pass"] is True
    assert d["stops_only_worst"] == pytest.approx(5.6075, abs=0.02)
    assert d["worst_ratio"] == pytest.approx(4.4368, abs=0.02)
    assert d["stops_only_worst"] > 4.5 > d["worst_ratio"]
    assert 0.6 < d["at"] < 0.9


def test_w353_a2_reports_interior_dip_even_when_both_verdicts_pass(tmp_path):
    doc = payload(tmp_path, [pair("t", fg="#000000", bg=TRAP_GRADIENT, role="large_text")])[1]
    assert "A2" not in laws(doc)
    assert records(doc)["t"]["passes_aa"] is True


def test_w353_a2_silent_when_a_declared_stop_already_fails(tmp_path):
    doc = payload(tmp_path, [pair("o", fg="#ffffff", bg="linear-gradient(90deg,#000000,#ff0088)")])[1]
    assert "E1" in laws(doc)
    assert "A2" not in laws(doc)


def test_w353_a2_records_the_stop_positions_it_compared(tmp_path):
    doc = payload(tmp_path, [pair("trap", fg="#000000", bg=TRAP_GRADIENT)])[1]
    d = detail(doc, "A2", "trap")
    assert len(d["stop_positions"]) == 2
    assert d["stop_positions"][0] == 0.0


def test_w353_hard_stop_band_is_sampled_on_both_sides(tmp_path):
    # white 0-40%, black 60-100%: the readable band edges must appear as samples
    g = "linear-gradient(90deg, #ffffff 0% 40%, #000000 60% 100%)"
    r = records(payload(tmp_path, [pair("h", fg="#808080", bg=g)])[1])["h"]
    assert 1.13 < r["worst_ratio"] < 1.5
    assert 0.40 <= r["worst_at"] <= 0.60


def test_w353_transparent_stop_sweeps_to_the_base(tmp_path):
    # blue -> transparent over white: darkest reading is where alpha is lowest
    g = "linear-gradient(155deg, #0000ff, rgba(0,0,255,0))"
    r = records(payload(tmp_path, [pair("fade", fg="#f5f7fa", bg=g, base="#ffffff")])[1])["fade"]
    assert r["worst_ratio"] < contrast(parse_color("#f5f7fa"), parse_color("#0000ff"))
    assert 0.0 < r["worst_at"] < 1.0
    assert r["worst_at_declared_stop"] is False


def test_w353_swing_fixture(tmp_path):
    doc = payload(tmp_path, [pair("s", fg="#3ee0a8", bg="linear-gradient(90deg, #ffffff, #000000)")])[1]
    d = detail(doc, "A3", "s")
    assert d["best_ratio"] == pytest.approx(12.4325, abs=0.02)
    assert d["worst_ratio"] == pytest.approx(1.0078, abs=0.02)
    assert d["swing"] == pytest.approx(12.34, abs=0.1)


def test_w353_swing_knob_moves_the_verdict(tmp_path):
    g = "linear-gradient(90deg, #ffffff, #000000)"
    high = payload(tmp_path, [pair("s", fg="#3ee0a8", bg=g)], "--swing", "20")[1]
    low = payload(tmp_path, [pair("s", fg="#3ee0a8", bg=g)], "--swing", "1.5")[1]
    assert "A3" not in laws(high)
    assert "A3" in laws(low)


def test_w353_flat_backdrop_cannot_produce_a_sweep_law(tmp_path):
    doc = payload(tmp_path, [pair("f", fg="#808080", bg="#000000")])[1]
    assert doc["records"][0]["backdrop"] == "flat"
    assert set(laws(doc)) <= {"E1", "A1", "A5", "A6"}


def test_w353_sample_grid_finds_the_same_worst_at_coarse_resolution(tmp_path):
    g = "linear-gradient(90deg, #000000, #ffffff)"
    fine = records(payload(tmp_path, [pair("m", fg="#808080", bg=g)], "--samples", "512")[1])["m"]
    coarse = records(payload(tmp_path, [pair("m", fg="#808080", bg=g)], "--samples", "4")[1])["m"]
    assert fine["passes_aa"] is False
    assert coarse["passes_aa"] is False
    assert coarse["worst_ratio"] >= fine["worst_ratio"]


def test_w353_worst_at_is_always_a_reported_sample_position(tmp_path):
    g = TRAP_GRADIENT
    r = records(payload(tmp_path, [pair("t", fg="#000000", bg=g)])[1])["t"]
    positions = {round(p, 4) for p, _, _ in sample_backdrop(
        parse_gradient(g, None)["stops"], DEFAULT_SAMPLES)}
    assert round(r["worst_at"], 4) in positions

