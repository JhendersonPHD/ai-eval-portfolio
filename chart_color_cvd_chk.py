"""CVD-safe chart palette checker (pure Python, stdlib only).

Adjacent series colors must stay distinguishable under color-vision
shifts, not just in normal vision. This module checks only adjacent
pairs (the pairs a reader actually confuses first) using the Machado
2009 simulation and CIELAB (CIE76) distance already pinned in
``palette_contrast_qa`` — one source of truth for the colour maths.

Public API:
    perceptual_distance(hex_a, hex_b, deficiency=None, severity=100)
    check_pair(hex_a, hex_b, *, min_delta_e, deficiencies, severity)
    check_adjacent_palette(palette, *, min_delta_e=10.0, ...)
"""
from palette_contrast_qa import (delta_e_ab, parse_hex, parse_palette,
                                 simulate, srgb_to_lab)

SCHEMA = "l3-portfolio/chart-color-cvd-chk/v1"
DEFAULT_MIN_DELTA_E = 10.0
DEFAULT_DEFICIENCIES = ("protan", "deutan", "tritan")


def perceptual_distance(hex_a, hex_b, deficiency=None, severity=100):
    """CIE76 dE*ab between two hex colors, optionally CVD-simulated."""
    rgb_a, rgb_b = parse_hex(hex_a), parse_hex(hex_b)
    if deficiency is not None:
        rgb_a = simulate(rgb_a, deficiency, severity=severity)
        rgb_b = simulate(rgb_b, deficiency, severity=severity)
    return delta_e_ab(srgb_to_lab(rgb_a), srgb_to_lab(rgb_b))


def check_pair(hex_a, hex_b, *, min_delta_e=DEFAULT_MIN_DELTA_E,
               deficiencies=DEFAULT_DEFICIENCIES, severity=100):
    """Distance of one pair in normal vision and under each CVD shift."""
    by_deficiency = {name: perceptual_distance(hex_a, hex_b, name,
                                               severity=severity)
                     for name in deficiencies}
    worst_name = min(by_deficiency, key=by_deficiency.get) if by_deficiency else None
    worst = by_deficiency[worst_name] if worst_name else None
    return {"a_hex": hex_a, "b_hex": hex_b,
            "normal_delta_e": perceptual_distance(hex_a, hex_b),
            "by_deficiency": by_deficiency,
            "worst_deficiency": worst_name, "worst_delta_e": worst,
            "min_delta_e": min_delta_e,
            "ok": worst is not None and worst >= min_delta_e}


def check_adjacent_palette(palette, *, min_delta_e=DEFAULT_MIN_DELTA_E,
                           deficiencies=DEFAULT_DEFICIENCIES, severity=100):
    """Check every adjacent pair in a palette (hex list or series doc)."""
    series = parse_palette(palette)
    if len(series) < 2:
        raise ValueError("palette needs at least 2 series colors")
    pairs = []
    for (name_a, hex_a, _), (name_b, hex_b, _) in zip(series, series[1:]):
        pair = check_pair(hex_a, hex_b, min_delta_e=min_delta_e,
                          deficiencies=deficiencies, severity=severity)
        pairs.append({"a": name_a, "b": name_b, **pair})
    worst = min(pairs, key=lambda p: p["worst_delta_e"])
    return {"schema": SCHEMA, "ok": all(p["ok"] for p in pairs),
            "min_delta_e": min_delta_e, "deficiencies": list(deficiencies),
            "severity": severity, "checked_pairs": len(pairs),
            "pairs": pairs,
            "worst_pair": {"a": worst["a"], "b": worst["b"],
                           "worst_deficiency": worst["worst_deficiency"],
                           "worst_delta_e": worst["worst_delta_e"]}}
