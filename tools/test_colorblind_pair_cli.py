#!/usr/bin/env python3
"""Tests for colorblind_pair_cli — channel attribution, capacity, CLI contract.

Behaviour-level: verdicts, capacity sets, exit codes, protected paths. Tiny
tmp_path fixtures only. The table cross-check against cvd_palette_chk is the
anti-drift lock for the embedded Machado copy.
"""

import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import colorblind_pair_cli as cbp  # noqa: E402

CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "colorblind_pair_cli.py")


def run_cli(*args, stdin=None):
    proc = subprocess.run([sys.executable, CLI] + list(args),
                          input=stdin, capture_output=True, text=True, timeout=60)
    return proc


# ---------------------------------------------------------------- table drift

def test_table_matches_sibling_exactly():
    cvd = pytest.importorskip("cvd_palette_chk")
    assert cbp.MACHADO2009 == cvd.MACHADO2009


def test_table_shape():
    assert sorted(cbp.MACHADO2009) == ["deutan", "protan", "tritan"]
    for kind, table in cbp.MACHADO2009.items():
        assert sorted(table) == list(range(0, 101, 10)), kind
        for matrix in table.values():
            assert len(matrix) == 3
            assert all(len(row) == 3 for row in matrix)


def test_rows_sum_to_one():
    for kind, table in cbp.MACHADO2009.items():
        for sev, matrix in table.items():
            for row in matrix:
                assert abs(sum(row) - 1.0) < 5e-5, (kind, sev, row)


def test_severity_zero_is_identity():
    for kind, matrix in ((k, cbp.MACHADO2009[k][0]) for k in cbp.MACHADO2009):
        for r in range(3):
            for c in range(3):
                assert matrix[r][c] == pytest.approx(1.0 if r == c else 0.0,
                                                     abs=1e-9), kind


def test_machado_matrix_interpolates():
    mid = cbp.machado_matrix("protan", 55)
    lo, hi = cbp.MACHADO2009["protan"][50], cbp.MACHADO2009["protan"][60]
    assert mid[0][0] == pytest.approx(0.5 * lo[0][0] + 0.5 * hi[0][0])
    assert cbp.machado_matrix("deutan", 20) == cbp.MACHADO2009["deutan"][20]
    assert cbp.machado_matrix("deutan", 100) == cbp.MACHADO2009["deutan"][100]
    with pytest.raises(cbp.InputError):
        cbp.machado_matrix("achroma", 50)
    with pytest.raises(cbp.InputError):
        cbp.machado_matrix("protan", 101)


def test_simulate_matches_sibling():
    cvd = pytest.importorskip("cvd_palette_chk")
    for rgb in [(230, 159, 0), (0, 114, 178), (255, 0, 0), (0, 0, 0)]:
        for kind in ("protan", "deutan", "tritan"):
            for sev in (0, 50, 100):
                assert cbp.simulate(rgb, kind, sev) == cvd.simulate(rgb, kind, sev), (rgb, kind, sev)


def test_neutral_invariance():
    for grey in (0, 32, 96, 128, 200, 255):
        rgb = (grey, grey, grey)
        for kind in cbp.MACHADO2009:
            for sev in (0, 45, 100):
                assert cbp.simulate(rgb, kind, sev) == rgb


# ---------------------------------------------------------------- colour maths

def test_parse_hex_forms():
    assert cbp.parse_hex("#ff8800") == (255, 136, 0)
    assert cbp.parse_hex("#F08") == (255, 0, 136)
    assert cbp.parse_hex("0072b2") == (0, 114, 178)
    assert cbp.parse_hex("  #000000 ") == (0, 0, 0)


def test_parse_hex_rejects():
    for bad in ("#ff", "notacolor", "#12345", "", None, "#12345g7",
                "#1234567"):
        with pytest.raises(cbp.InputError):
            cbp.parse_hex(bad)


def test_to_hex_roundtrip():
    for value in ("#e69f00", "#000000", "#ffffff", "#0a1b2c"):
        assert cbp.to_hex(cbp.parse_hex(value)) == value


def test_luminance_bounds_and_extremes():
    assert cbp.relative_luminance((0, 0, 0)) == 0.0
    assert cbp.relative_luminance((255, 255, 255)) == pytest.approx(1.0)
    assert cbp.relative_luminance((255, 0, 0)) == pytest.approx(0.2126)
    assert cbp.relative_luminance((0, 255, 0)) == pytest.approx(0.7152)
    assert 0.0 <= cbp.relative_luminance((230, 159, 0)) <= 1.0


def test_contrast_ratio():
    assert cbp.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0)
    assert cbp.contrast_ratio((255, 255, 255), (0, 0, 0)) == pytest.approx(21.0)
    assert cbp.contrast_ratio((10, 20, 30), (10, 20, 30)) == pytest.approx(1.0)
    assert cbp.contrast_ratio((200, 30, 30), (30, 30, 200)) >= 1.0


def test_greyscale_is_constant_and_lum_ordered():
    g = cbp.greyscale(cbp.parse_hex("#e69f00"))
    assert g[0] == g[1] == g[2]
    assert g == cbp.greyscale(cbp.parse_hex("#e69f00"))
    light = cbp.greyscale((240, 240, 240))
    dark = cbp.greyscale((20, 20, 20))
    assert light[0] > dark[0]
    for rgb in ((0, 0, 0), (255, 255, 255), (127, 127, 127)):
        assert cbp.greyscale(rgb) == rgb or abs(cbp.greyscale(rgb)[0] - rgb[0]) <= 1


def test_lab_roundtrip_stable():
    for rgb in [(230, 159, 0), (0, 0, 0), (255, 255, 255), (13, 150, 220)]:
        back = cbp.lab_to_srgb(cbp.srgb_to_lab(rgb))
        assert max(abs(a - b) for a, b in zip(back, rgb)) <= 2


def test_delta_e_identity_and_symmetry():
    lab = cbp.srgb_to_lab((0, 114, 178))
    for fn in (cbp.delta_e_ab, cbp.delta_e_94, cbp.delta_e_00):
        assert fn(lab, lab) == pytest.approx(0.0, abs=1e-9)
        other = cbp.srgb_to_lab((213, 94, 0))
        assert fn(lab, other) == pytest.approx(fn(other, lab), rel=1e-12)
        assert fn(lab, other) >= 0.0


def test_delta_e_cie76_triangle_inequality():
    pts = [cbp.srgb_to_lab(c) for c in
           ((0, 0, 0), (255, 255, 255), (128, 0, 0), (0, 200, 90), (240, 240, 10))]
    for a, b, c in [(pts[i], pts[j], pts[k]) for i in range(5)
                    for j in range(5) for k in range(5)]:
        assert cbp.delta_e_ab(a, c) <= cbp.delta_e_ab(a, b) + cbp.delta_e_ab(b, c) + 1e-9


def test_delta_e_cie76_known_pair():
    d = cbp.delta_e_ab(cbp.srgb_to_lab((0, 0, 0)), cbp.srgb_to_lab((0, 0, 0)))
    assert d == 0.0
    big = cbp.delta_e_ab(cbp.srgb_to_lab((0, 0, 0)), cbp.srgb_to_lab((255, 255, 255)))
    assert 99.0 < big < 101.0    # L* 0 vs 100


def test_cie00_matches_sharma_table_i():
    # Sharma, Wu & Dalal 2005 Table I rows 1 and 7 — published dE00,
    # byte-transcribed; the implementation reproduces both to 1e-3.
    assert cbp.delta_e_00((50.0000, 2.6772, -79.7751),
                          (50.0000, 0.0000, -82.7485)) == pytest.approx(
        2.0425, abs=1e-3)
    assert cbp.delta_e_00((50.0000, 0.0000, 0.0000),
                          (50.0000, -1.0000, 2.0000)) == pytest.approx(
        2.3669, abs=1e-3)


def test_cie94_below_cie76_for_chroma():
    a = cbp.srgb_to_lab((230, 159, 0))
    b = cbp.srgb_to_lab((255, 180, 40))
    assert cbp.delta_e_94(a, b) <= cbp.delta_e_ab(a, b) + 1e-9


# ------------------------------------------------------------------ verdicts

def test_identical_below_threshold():
    p = cbp.pair_eval((0, 0, 0), (0, 0, 0))
    assert p["verdict"] == "identical" and p["channel"] == "none"
    assert p["de_normal"] == 0.0 and p["flag"]
    assert p["lum_ratio"] == 1.0


def test_print_fragile_pair():
    # Okabe-Ito orange vs sky blue: huge hue gap, near-equal luminance.
    p = cbp.pair_eval(cbp.parse_hex("#e69f00"), cbp.parse_hex("#56b4e9"))
    assert p["de_normal"] > 50            # a trichromat sees a big difference
    assert p["de_grey"] < cbp.JND         # in greyscale they are the same grey
    assert p["verdict"] == "fragile"
    assert p["channel"] == "chromatic"    # only the hue channel carries it
    assert p["chromatic_ok"] and not p["luminance_ok"]
    assert not p["flag"] and p["borderline"]


def test_luminance_only_fragile():
    # #006600 vs #ff0000: dichromat-similar, clearly different lightness.
    p = cbp.pair_eval(cbp.parse_hex("#006600"), cbp.parse_hex("#ff0000"))
    assert p["de_seen"] < cbp.JND
    assert p["de_grey"] >= cbp.JND
    assert p["verdict"] == "fragile" and p["channel"] == "luminance"
    assert not p["chromatic_ok"] and p["luminance_ok"]


def test_collapses_pair():
    p = cbp.pair_eval(cbp.parse_hex("#003399"), cbp.parse_hex("#333399"))
    assert p["verdict"] == "collapses" and p["channel"] == "none"
    assert p["de_normal"] >= cbp.JND      # a trichromat CAN tell them apart
    assert p["de_seen"] < cbp.JND and p["de_grey"] < cbp.JND
    assert p["flag"] and not p["borderline"]


def test_robust_pair():
    p = cbp.pair_eval(cbp.parse_hex("#000000"), cbp.parse_hex("#f0e442"))
    assert p["verdict"] == "robust" and p["channel"] == "both"
    assert p["de_seen"] >= cbp.JND and p["de_grey"] >= cbp.JND
    assert not p["flag"] and not p["borderline"]
    assert p["lum_ratio"] > 10


def test_de_seen_is_min_over_deficiencies():
    p = cbp.pair_eval((200, 30, 30), (30, 30, 200))
    assert p["de_seen"] == min(p["de_seen_by_deficiency"].values())
    assert p["worst_deficiency"] in p["de_seen_by_deficiency"]
    q = cbp.pair_eval((200, 30, 30), (30, 30, 200), deficiencies=("tritan",))
    assert set(q["de_seen_by_deficiency"]) == {"tritan"}
    assert q["worst_deficiency"] == "tritan"


def test_severity_zero_keeps_normal_separation():
    p = cbp.pair_eval(cbp.parse_hex("#e69f00"), cbp.parse_hex("#56b4e9"),
                      severity=0)
    assert p["de_seen"] == pytest.approx(p["de_normal"], abs=1e-3)
    # but greyscale still collapses: severity is not the print axis
    assert p["de_grey"] < cbp.JND
    assert p["verdict"] == "fragile"


def test_threshold_moves_the_line():
    a, b = cbp.parse_hex("#006600"), cbp.parse_hex("#ff0000")
    loose = cbp.pair_eval(a, b, threshold=1.0)
    strict = cbp.pair_eval(a, b, threshold=50.0)
    absurd = cbp.pair_eval(a, b, threshold=200.0)
    assert loose["verdict"] == "robust" and loose["channel"] == "both"
    # a 50-JND bar kills both channels for this pair (seen 2.1, grey 16.2)
    assert strict["verdict"] == "collapses"
    # past de_normal even normal vision cannot separate them
    assert absurd["verdict"] == "identical"
    assert absurd["flag"] and not loose["flag"]


def test_lum_below_convention_flag():
    p = cbp.pair_eval(cbp.parse_hex("#e69f00"), cbp.parse_hex("#56b4e9"))
    assert p["lum_below_convention"]           # 1.02x < 1.5
    q = cbp.pair_eval((0, 0, 0), (255, 255, 255))
    assert not q["lum_below_convention"]


def test_pair_eval_rejects_bad_args():
    with pytest.raises(cbp.InputError):
        cbp.pair_eval((0, 0, 0), (1, 2, 3), metric_name="cie99")
    with pytest.raises(cbp.InputError):
        cbp.pair_eval((0, 0, 0), (1, 2, 3), deficiencies=())
    with pytest.raises(cbp.InputError):
        cbp.pair_eval((0, 0, 0), (1, 2, 3), deficiencies=("octopus",))


def test_metrics_available_and_reject():
    a, b = cbp.parse_hex("#e69f00"), cbp.parse_hex("#56b4e9")
    for metric in ("cie76", "cie94", "cie00"):
        p = cbp.pair_eval(a, b, metric_name=metric)
        assert p["de_normal"] > 0


def test_classify_buckets():
    pairs = [
        {"verdict": "robust", "a": "x", "b": "y"},
        {"verdict": "identical", "a": "x", "b": "z"},
        {"verdict": "collapses", "a": "y", "b": "z"},
        {"verdict": "fragile", "a": "y", "b": "w"},
        {"verdict": "robust", "a": "z", "b": "w"},
    ]
    buckets = cbp.classify(pairs)
    assert len(buckets["robust"]) == 2
    assert buckets["identical"] == [pairs[1]]
    assert buckets["collapses"] == [pairs[2]]
    assert buckets["fragile"] == [pairs[3]]


# ------------------------------------------------------------------ capacity

def test_max_clique_small_graphs():
    adj = {0: {1}, 1: {0, 2}, 2: {1}}             # path 0-1-2
    assert len(cbp.max_clique(adj, [0, 1, 2])) == 2
    adj = {0: {1, 2}, 1: {0, 2}, 2: {0, 1}}       # triangle
    assert cbp.max_clique(adj, [0, 1, 2]) == [0, 1, 2]
    adj = {0: set(), 1: set(), 2: set()}          # edgeless
    assert len(cbp.max_clique(adj, [0, 1, 2])) == 1
    assert cbp.max_clique({}, []) == []


def test_max_clique_deterministic_on_ties():
    adj = {0: {1}, 1: {0}, 2: {3}, 3: {2}}        # two disjoint edges
    first = cbp.max_clique(adj, [0, 1, 2, 3])
    for _ in range(6):
        assert cbp.max_clique(adj, [0, 1, 2, 3]) == first
    assert len(first) == 2


def test_max_clique_is_a_clique():
    adj = {0: {1, 2}, 1: {0, 2, 3}, 2: {0, 1, 3}, 3: {1, 2}}
    clique = cbp.max_clique(adj, [0, 1, 2, 3])
    for a in clique:
        for b in clique:
            if a != b:
                assert b in adj[a]
    assert len(clique) == 3


def test_longest_run():
    assert cbp.longest_run([True, True, False, True], 4) == 3
    assert cbp.longest_run([False, False, False], 4) == 1
    assert cbp.longest_run([True, True, True], 4) == 4
    assert cbp.longest_run([], 0) == 0


def test_greyscale_is_harsher_than_deficiency():
    # the print axis is not softer than the CVD axis: equal-luminance pairs die
    # in greyscale while dichromats may still separate them
    a, b = cbp.parse_hex("#e69f00"), cbp.parse_hex("#56b4e9")
    p = cbp.pair_eval(a, b)
    assert p["de_grey"] < p["de_seen"]
    assert p["verdict"] == "fragile"


def test_luminance_difference_survives_both_axes():
    # black vs yellow: lightness gap -> survives dichromacy AND print
    a, b = (0, 0, 0), (240, 228, 66)
    p = cbp.pair_eval(a, b)
    assert p["de_grey"] >= cbp.JND and p["de_seen"] >= cbp.JND
    assert p["verdict"] == "robust"


def test_audit_palette_okabe_ito():
    res = cbp.audit_palette([(None, h) for h in
                            ["#e69f00", "#56b4e9", "#009e73", "#f0e442",
                             "#0072b2", "#d55e00", "#cc79a7", "#000000"]])
    assert res["n_series"] == 8
    assert len(res["pairs"]) == 28            # 8 choose 2
    assert res["counts"]["robust"] + res["counts"]["fragile"] \
        + res["counts"]["collapses"] + res["counts"]["identical"] == 28
    assert res["capacity_robust"] == 7        # equal-luminance pair drops out
    assert res["capacity_usable"] == 8
    assert res["counts"]["fragile"] == 1
    assert res["findings"] == []
    assert res["mode"] == "all_pairs"
    assert len(res["robust_set"]) == 7
    assert res["borderline"][0]["channel"] == "chromatic"


def test_audit_palette_capacity_le_findings():
    # a palette whose every pair collapses has robust capacity 1 or less
    res = cbp.audit_palette([(None, h) for h in ["#003399", "#333399", "#0000cc"]])
    assert res["findings"]
    assert res["capacity_robust"] <= 2
    assert res["capacity_robust"] <= res["capacity_usable"]


def test_audit_palette_rejects_short():
    with pytest.raises(cbp.InputError):
        cbp.audit_palette([(None, "#000000")])
    with pytest.raises(cbp.InputError):
        cbp.audit_palette([])


def test_adjacent_mode_grades_only_neighbours():
    res = cbp.audit_palette([(None, h) for h in
                             ["#e69f00", "#56b4e9", "#009e73", "#f0e442"]],
                            adjacent=True)
    assert res["mode"] == "adjacent"
    assert len(res["pairs"]) == 3               # n-1, not 6
    assert {tuple(sorted((p["i"], p["j"]))) for p in res["pairs"]} == \
        {(0, 1), (1, 2), (2, 3)}
    assert res["capacity_robust"] <= 4
    assert res["capacity_usable"] <= 4


def test_adjacent_longest_run_not_clique():
    # r-g-b-r: only the first red/green adjacency is print-fragile-ish; the run
    # must measure consecutive survivors, so capacity can be shorter than a clique
    res = cbp.audit_palette([(None, h) for h in
                             ["#003399", "#333399", "#000000", "#f0e442"]],
                            adjacent=True)
    collapse = [p for p in res["pairs"] if p["i"] == 0 and p["j"] == 1][0]
    assert collapse["verdict"] == "collapses"
    assert res["capacity_usable"] < 4


def test_adjacency_and_all_pairs_helpers():
    assert cbp.adjacency(3) == [(0, 1), (1, 2)]
    assert cbp.adjacency(0) == []
    assert cbp.adjacency(1) == []
    assert cbp.all_pairs(3) == [(0, 1), (0, 2), (1, 2)]


# ------------------------------------------------------------------ inputs

def test_parse_palette_shapes():
    assert cbp.parse_palette(["#000000", "#ffffff"]) == \
        [(None, [(None, "#000000"), (None, "#ffffff")])]
    assert cbp.parse_palette({"series": ["#000000", "#ffffff"]}) == \
        [(None, [(None, "#000000"), (None, "#ffffff")])]
    (name, series), = cbp.parse_palette(
        {"series": [{"name": "gpt", "color": "#0072b2"},
                    {"name": "claude", "colour": "#d55e00"}]})
    assert name is None
    assert series == [("gpt", "#0072b2"), ("claude", "#d55e00")]
    two = cbp.parse_palette({"palettes": {"a": ["#000000", "#ffffff"],
                                          "b": [{"color": "#f00"},
                                                {"color": "#00f"}]}})
    assert [n for n, _ in two] == ["a", "b"]
    assert two[1][1][0][1] == "#f00"


def test_parse_palette_rejects():
    for bad in (5, "nope", {"notseries": []}, {"palettes": {}},
                {"palettes": {"a": [1, 2]}}, [{"weird": True}]):
        with pytest.raises(cbp.InputError):
            cbp.parse_palette(bad)


def test_collect_svg_colors():
    text = ('<svg><rect fill="#E69F00" stroke="#0072b2"/>'
            '<path fill="#e69f00"/><circle fill="#009e73"/>'
            '<line stroke="#333"/></svg>')
    assert cbp.collect_svg_colors(text) == ["#e69f00", "#0072b2", "#009e73",
                                            "#333333"]


def test_collect_svg_colors_skips_named_and_missing():
    assert cbp.collect_svg_colors('<g fill="none"/><rect fill="red"/>') == []
    assert cbp.collect_svg_colors('<rect fill="rgb(1,2,3)"/>') == []


def test_guard_path_protected(tmp_path):
    cbp.guard_path(str(tmp_path / "ok.json"), "input")   # allowed
    for bad in ("/home/jonathon/ZWork/x.json", "/home/jonathon/Probate/y",
                "koopa:/mnt/backup/z.json"):
        with pytest.raises(cbp.InputError):
            cbp.guard_path(bad, "input")


def test_load_palettes_from_file(tmp_path):
    p = tmp_path / "pal.json"
    p.write_text(json.dumps({"palettes": {"one": ["#000000", "#ffffff"],
                                          "two": ["#e69f00", "#56b4e9"]}}))
    loaded = cbp.load_palettes([str(p)])
    assert [name for name, _ in loaded] == ["one", "two"]
    with pytest.raises(cbp.InputError):
        cbp.load_palettes(["/home/jonathon/ZWork/pal.json"])
    missing = tmp_path / "nope.json"
    with pytest.raises(cbp.InputError):
        cbp.load_palettes([str(missing)])
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(cbp.InputError):
        cbp.load_palettes([str(bad)])


# ------------------------------------------------------------------ self audit

def test_self_audit_clean_on_real_results():
    palettes = [("p", [(None, h) for h in
                       ["#e69f00", "#56b4e9", "#009e73", "#f0e442"]])]
    results = cbp.audit(palettes)
    assert cbp.self_audit(results) == []


def test_self_audit_catches_table_tampering(monkeypatch):
    tampered = {k: {s: tuple(tuple(v + 1e-4 for v in row)
                            for row in matrix)
                    for s, matrix in table.items()}
                for k, table in cbp.MACHADO2009.items()}
    monkeypatch.setattr(cbp, "MACHADO2009", tampered)
    problems = cbp.self_audit([])
    assert problems                       # row sums / identity broken


def test_self_audit_catches_capacity_inconsistency():
    results = cbp.audit([("p", [(None, "#000000"), (None, "#ffffff")])])
    results[0]["capacity_robust"] = 99
    assert any("capacity" in p for p in cbp.self_audit(results))


# ------------------------------------------------------------------ CLI

OI = "e69f00,56b4e9,009e73,f0e442,0072b2,d55e00,cc79a7,000000"
COLLAPSE = "003399,333399,0000cc"


def test_cli_hex_ok():
    assert cbp.main(["--hex", OI, "--quiet"]) == cbp.EXIT_OK


def test_cli_gate_fires_on_findings():
    assert cbp.main(["--hex", COLLAPSE, "--gate", "--quiet"]) == cbp.EXIT_FINDINGS
    assert cbp.main(["--hex", "000000,f0e442", "--gate", "--quiet"]) == cbp.EXIT_OK


def test_cli_check_passes():
    assert cbp.main(["--hex", OI, "--check", "--quiet"]) == cbp.EXIT_OK
    assert cbp.main(["--hex", OI, "--check", "--metric", "cie00",
                     "--quiet"]) == cbp.EXIT_OK


def test_cli_usage_errors():
    assert cbp.main([]) == cbp.EXIT_USAGE
    assert cbp.main(["--hex", "e69f00"]) == cbp.EXIT_USAGE      # < 2 colours
    assert cbp.main(["--hex", "zzzzzz,000000"]) == cbp.EXIT_USAGE
    assert cbp.main(["--hex", OI, "--severity", "101"]) == cbp.EXIT_USAGE
    assert cbp.main(["--hex", OI, "--severity", "-1"]) == cbp.EXIT_USAGE
    assert cbp.main(["--hex", OI, "--threshold", "0"]) == cbp.EXIT_USAGE
    assert cbp.main(["--hex", OI, "--min-lum-ratio", "0.5"]) == cbp.EXIT_USAGE
    assert cbp.main(["/nonexistent/dir/pal.json"]) == cbp.EXIT_USAGE
    assert cbp.main(["/home/jonathon/ZWork/pal.json"]) == cbp.EXIT_USAGE


def test_cli_adjacent_and_severity():
    assert cbp.main(["--hex", OI, "--adjacent", "--quiet"]) == cbp.EXIT_OK
    assert cbp.main(["--hex", OI, "--severity", "55", "--deficiency",
                     "deutan", "--quiet"]) == cbp.EXIT_OK


def test_cli_out_json(tmp_path):
    out = tmp_path / "report.json"
    assert cbp.main(["--hex", OI, "--json", "--out", str(out)]) == cbp.EXIT_OK
    payload = json.loads(out.read_text())
    assert payload["schema"] == "l3-portfolio/colorblind-pair/v1"
    assert payload["options"]["adjacent"] is False
    assert payload["summary"]["palettes"] == 1
    assert payload["summary"]["pairs"] == 28
    pal = payload["palettes"][0]
    assert pal["capacity_robust"] == 7
    assert {"a", "b", "verdict", "channel", "de_seen", "de_grey",
            "lum_ratio"} <= set(pal["pairs"][0])


def test_cli_out_text(tmp_path):
    out = tmp_path / "report.txt"
    assert cbp.main(["--hex", COLLAPSE, "--out", str(out)]) == cbp.EXIT_OK
    text = out.read_text()
    assert "collapses" in text and "capacity:" in text


def test_cli_out_protected_refused():
    assert cbp.main(["--hex", OI, "--out",
                     "/home/jonathon/ZWork/x.json"]) == cbp.EXIT_USAGE


def test_cli_palette_file(tmp_path):
    p = tmp_path / "pal.json"
    p.write_text(json.dumps({"series": [{"name": "base", "color": "#000000"},
                                        {"name": "sota", "color": "#f0e442"}]}))
    assert cbp.main([str(p), "--quiet"]) == cbp.EXIT_OK
    bad = tmp_path / "bad.json"
    bad.write_text("[1, 2]")
    assert cbp.main([str(bad)]) == cbp.EXIT_USAGE


def test_cli_svg(tmp_path):
    svg = tmp_path / "chart.svg"
    svg.write_text('<svg><rect fill="#e69f00" stroke="#56b4e9"/>'
                   '<rect fill="#009e73"/></svg>')
    assert cbp.main(["--svg", str(svg), "--quiet"]) == cbp.EXIT_OK
    tiny = tmp_path / "tiny.svg"
    tiny.write_text('<svg><rect fill="#e69f00"/></svg>')
    assert cbp.main(["--svg", str(tiny)]) == cbp.EXIT_USAGE


def test_cli_demo(tmp_path):
    d = tmp_path / "demo"
    assert cbp.main(["--demo", str(d), "--quiet"]) == cbp.EXIT_OK
    assert (d / "colorblind-pair-demo.json").exists()


def test_cli_quiet_suppresses_stdout(capsys):
    cbp.main(["--hex", OI, "--quiet"])
    assert capsys.readouterr().out == ""
    cbp.main(["--hex", "000000,f0e442"])
    assert "capacity:" in capsys.readouterr().out


def test_cli_subprocess_smoke():
    proc = run_cli("--version")
    assert proc.returncode == 0 and proc.stdout.strip() == cbp.VERSION
    proc = run_cli("--help")
    assert proc.returncode == 0 and "--adjacent" in proc.stdout
    proc = run_cli("--hex", COLLAPSE, "--gate")
    assert proc.returncode == 1 and "collapses" in proc.stdout


def test_stdin_dash(monkeypatch):
    import io
    monkeypatch.setattr(sys, "stdin", io.StringIO('["#000000", "#f0e442"]'))
    assert cbp.main(["-", "--quiet"]) == cbp.EXIT_OK


def test_render_text_lists_channels():
    results = cbp.audit([("demo", [(None, "#e69f00"), (None, "#56b4e9")])])
    text = cbp.render_text(results, ("protan", "deutan"), 100.0, "cie76",
                           cbp.JND, cbp.MIN_LUM_RATIO, False)
    assert "fragile" in text and "grey=" in text and "lum=" in text
    assert "capacity: robust=" in text
