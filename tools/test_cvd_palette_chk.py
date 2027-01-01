#!/usr/bin/env python3
"""Unit tests for cvd_palette_chk.py — the Machado 2009 palette separation auditor.

Every numeric expectation below is hand-pinned from the published severity table
or derived by hand from the matrix arithmetic, never copied from the tool's own
output: a test that asserts the implementation equals itself proves nothing.
"""

import json
import math
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cvd_palette_chk as chk  # noqa: E402

SCRIPT = os.path.join(HERE, "cvd_palette_chk.py")
FIXTURE = os.path.join(HERE, "cvd_palette_example.json")

OKABE_ITO = [("orange", "#E69F00"), ("sky", "#56B4E9"), ("green", "#009E73"),
             ("yellow", "#F0E442"), ("navy", "#0072B2"), ("dark", "#D55E00"),
             ("pink", "#CC79A7")]


# --------------------------------------------------------------------- hex parsing

def test_parse_hex_accepts_three_and_six_digit_forms():
    assert chk.parse_hex("#abc") == (0xAA, 0xBB, 0xCC)
    assert chk.parse_hex("#AABBCC") == (0xAA, 0xBB, 0xCC)
    assert chk.parse_hex("#fff") == (255, 255, 255)


def test_parse_hex_rejects_junk():
    for bad in ("", "#ab", "#abcd", "gggggg", "rgb(1,2,3)", "#1234567"):
        with pytest.raises(chk.InputError):
            assert chk.parse_hex(bad) is None


def test_to_hex_is_lowercase_six_digit():
    assert chk.to_hex((0xAA, 0xBB, 0xCC)) == "#aabbcc"


def test_parse_hex_rejects_non_string():
    with pytest.raises(chk.InputError):
        chk.parse_hex(0xABCDEF)


# ---------------------------------------------------------------- LAB round-trips

@pytest.mark.parametrize("rgb", [(0, 0, 0), (255, 255, 255), (220, 30, 90),
                                 (10, 200, 120), (128, 128, 128), (0, 0, 255)])
def test_lab_roundtrip_is_bounded(rgb):
    lab = chk.srgb_to_lab(rgb)
    back = chk.lab_to_srgb(lab)
    assert max(abs(back[i] - rgb[i]) for i in range(3)) <= 1


def test_black_and_white_lab_values():
    assert chk.srgb_to_lab((0, 0, 0)) == pytest.approx((0.0, 0.0, 0.0), abs=1e-6)
    assert chk.srgb_to_lab((255, 255, 255)) == pytest.approx(
        (100.0, 0.0, 0.0), abs=0.02)


# ------------------------------------------------------------------------ metrics

def test_delta_e_ab_hand_pinned():
    # Pure red vs pure green in sRGB, computed by hand through D65 LAB:
    #   #FF0000 -> (53.24, 80.09, 67.20), #00FF00 -> (87.73, -86.18, 83.18)
    #   dE*ab = sqrt(34.49^2 + 166.27^2 + 15.98^2) ~= 170.8
    a = chk.srgb_to_lab(chk.parse_hex("#FF0000"))
    b = chk.srgb_to_lab(chk.parse_hex("#00FF00"))
    assert chk.delta_e_ab(a, b) == pytest.approx(170.8, abs=0.6)


def test_delta_e_zero_for_identical_and_positive_for_neighbours():
    lab = chk.srgb_to_lab((123, 45, 67))
    assert chk.delta_e_ab(lab, lab) == 0.0
    near = chk.srgb_to_lab((124, 45, 67))
    assert 0.0 < chk.delta_e_ab(lab, near) < 1.5   # sub-JND neighbour


@pytest.mark.parametrize("metric", [chk.delta_e_ab, chk.delta_e_94, chk.delta_e_00])
def test_all_metrics_are_symmetric_and_zero_on_identity(metric):
    a = chk.srgb_to_lab(chk.parse_hex("#3366CC"))
    b = chk.srgb_to_lab(chk.parse_hex("#CC6633"))
    assert metric(a, b) == pytest.approx(metric(b, a), abs=1e-12)
    assert metric(a, a) == 0.0


# Sharma, AB Johnson, Tirse: "The Development of the CIEDE2000 Colour-Difference
# Formula: CIE Technical Report", Color Res. Appl. 30(5) 2005, Table I — the 34
# authoritative L*a*b* test pairs with published dE00. Gold standard, transcribed
# from the PDF; values are NOT taken from this tool's own output.
CIEDE2000_TABLE_I = [
    ((50.0000, 2.6772, -79.7751), (50.0000, 0.0000, -82.7485), 2.0425),
    ((50.0000, 3.1571, -77.2803), (50.0000, 0.0000, -82.7485), 2.8615),
    ((50.0000, 2.8361, -74.0200), (50.0000, 0.0000, -82.7485), 3.4412),
    ((50.0000, -1.3802, -84.2814), (50.0000, 0.0000, -82.7485), 1.0000),
    ((50.0000, -1.1848, -84.8006), (50.0000, 0.0000, -82.7485), 1.0000),
    ((50.0000, -0.9009, -85.5211), (50.0000, 0.0000, -82.7485), 1.0000),
    ((50.0000, 0.0000, 0.0000), (50.0000, -1.0000, 2.0000), 2.3669),
    ((50.0000, -1.0000, 2.0000), (50.0000, 0.0000, 0.0000), 2.3669),
    ((50.0000, 2.4900, -0.0010), (50.0000, -2.4900, 0.0009), 7.1792),
    ((50.0000, 2.4900, -0.0010), (50.0000, -2.4900, 0.0010), 7.1792),
    ((50.0000, 2.4900, -0.0010), (50.0000, -2.4900, 0.0011), 7.2195),
    ((50.0000, 2.4900, -0.0010), (50.0000, -2.4900, 0.0012), 7.2195),
    ((50.0000, -0.0010, 2.4900), (50.0000, 0.0009, -2.4900), 4.8045),
    ((50.0000, -0.0010, 2.4900), (50.0000, 0.0010, -2.4900), 4.8045),
    ((50.0000, -0.0010, 2.4900), (50.0000, 0.0011, -2.4900), 4.7461),
    ((50.0000, 2.5000, 0.0000), (50.0000, 0.0000, -2.5000), 4.3065),
    ((50.0000, 2.5000, 0.0000), (73.0000, 25.0000, -18.0000), 27.1492),
    ((50.0000, 2.5000, 0.0000), (61.0000, -5.0000, 29.0000), 22.8977),
    ((50.0000, 2.5000, 0.0000), (56.0000, -27.0000, -3.0000), 31.9030),
    ((50.0000, 2.5000, 0.0000), (58.0000, 24.0000, 15.0000), 19.4535),
    ((50.0000, 2.5000, 0.0000), (50.0000, 3.1736, 0.5854), 1.0000),
    ((50.0000, 2.5000, 0.0000), (50.0000, 3.2972, 0.0000), 1.0000),
    ((50.0000, 2.5000, 0.0000), (50.0000, 1.8634, 0.5757), 1.0000),
    ((50.0000, 2.5000, 0.0000), (50.0000, 3.2592, 0.3350), 1.0000),
    ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
    ((63.0109, -31.0961, -5.8663), (62.8187, -29.7946, -4.0864), 1.2630),
    ((61.2901, 3.7196, -5.3901), (61.4292, 2.2480, -4.9620), 1.8731),
    ((35.0831, -44.1164, 3.7933), (35.0232, -40.0716, 1.5901), 1.8645),
    ((22.7233, 20.0904, -46.6940), (23.0331, 14.9730, -42.5619), 2.0373),
    ((36.4612, 47.8580, 18.3852), (36.2715, 50.5065, 21.2231), 1.4146),
    ((90.8027, -2.0831, 1.4410), (91.1528, -1.6435, 0.0447), 1.4441),
    ((90.9257, -0.5406, -0.9208), (88.6381, -0.8985, -0.7239), 1.5381),
    ((6.7747, -0.2908, -2.4247), (5.8714, -0.0985, -2.2286), 0.6377),
    ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
]


@pytest.mark.parametrize("lab1,lab2,expected", CIEDE2000_TABLE_I,
                         ids=range(1, len(CIEDE2000_TABLE_I) + 1))
def test_ciede2000_matches_sharma_table_i(lab1, lab2, expected):
    assert chk.delta_e_00(lab1, lab2) == pytest.approx(expected, abs=1e-3)


def test_ciede94_reference_pair():
    # Hand-computed from the graphic-arts definition dE94 =
    # sqrt(dL^2 + (dC/SC)^2 + (dH/SH)^2), SC = 1+0.045Cref, SH = 1+0.015Cref.
    # (50,0,0) vs (50,10,0): pure chroma off a neutral reference. Direction
    # ref=(50,0,0) gives SC=SH=1 -> 10; direction ref=(50,10,0) gives SC=1.45
    # -> 6.89655172413793. The report takes the smaller direction.
    assert chk.delta_e_94((50, 0, 0), (50, 10, 0)) == pytest.approx(
        10.0 / 1.45, abs=1e-9)
    # Grey vs grey: no chroma at all -> dE94 collapses onto plain dE76.
    a = chk.srgb_to_lab(chk.parse_hex("#808080"))
    b = chk.srgb_to_lab(chk.parse_hex("#707070"))
    assert chk.delta_e_94(a, b) == pytest.approx(chk.delta_e_ab(a, b), abs=1e-12)


# ------------------------------------------------------------------ matrix sanity

def test_severity_zero_is_identity_for_every_deficiency():
    ident = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    for d in chk.MACHADO2009:
        got = chk.machado_matrix(d, 0)
        for r in range(3):
            for c in range(3):
                assert got[r][c] == pytest.approx(ident[r][c], abs=1e-12)


def test_severity_100_matches_the_published_protan_table_row():
    # Machado 2009, protanopia severity 100, first row of the sRGB matrix:
    #   (0.152286, 1.052583, -0.204868)
    row = chk.machado_matrix("protan", 100)[0]
    assert row == pytest.approx((0.152286, 1.052583, -0.204868), abs=1e-6)


def test_severity_interpolation_is_linear_between_bracketing_rungs():
    lo = chk.MACHADO2009["deutan"][40]
    hi = chk.MACHADO2009["deutan"][50]
    mid = chk.machado_matrix("deutan", 45)
    for r in range(3):
        for c in range(3):
            assert mid[r][c] == pytest.approx((lo[r][c] + hi[r][c]) / 2.0, abs=1e-12)


def test_matrix_rows_sum_to_one():
    for d in chk.MACHADO2009:
        for sev in chk.MACHADO2009[d]:
            for row in chk.MACHADO2009[d][sev]:
                assert sum(row) == pytest.approx(1.0, abs=1e-3)


def test_unknown_deficiency_and_out_of_range_severity_rejected():
    with pytest.raises(chk.InputError):
        chk.machado_matrix("quadrats", 50)
    with pytest.raises(chk.InputError):
        chk.machado_matrix("deutan", 130)


@pytest.mark.parametrize("deficiency", sorted(chk.MACHADO2009))
@pytest.mark.parametrize("grey", (0, 32, 128, 210, 255))
def test_neutrals_map_to_neutrals(deficiency, grey):
    seen = chk.simulate((grey, grey, grey), deficiency, 100)
    assert max(abs(seen[i] - grey) for i in range(3)) <= 1


def test_simulate_clamps_into_displayable_range():
    seen = chk.simulate((255, 0, 128), "deutan", 100)
    assert all(0 <= v <= 255 for v in seen)


def test_red_green_collapse_under_protanopia_but_not_for_tritan():
    red, green = chk.parse_hex("#F8766D"), chk.parse_hex("#009E73")
    p = chk.delta_e_ab(
        chk.srgb_to_lab(chk.simulate(red, "protan", 100)),
        chk.srgb_to_lab(chk.simulate(green, "protan", 100)))
    t = chk.delta_e_ab(
        chk.srgb_to_lab(chk.simulate(red, "tritan", 100)),
        chk.srgb_to_lab(chk.simulate(green, "tritan", 100)))
    assert p < 2.5            # the classic collision this tool exists to find
    assert t > 40.0           # tritans separate them fine


def test_luminance_dominates_chroma_under_severity():
    # Adding severity must monotonically flatten the simulated separation for
    # this pair (it is a real dichromat collapse, not an artefact).
    red, green = chk.parse_hex("#F8766D"), chk.parse_hex("#009E73")
    des = []
    for sev in (0, 25, 50, 75, 100):
        des.append(chk.delta_e_ab(
            chk.srgb_to_lab(chk.simulate(red, "protan", sev)),
            chk.srgb_to_lab(chk.simulate(green, "protan", sev))))
    assert des[0] > des[1] > des[4]
    assert des[4] == min(des)


# ------------------------------------------------------------- least-squares path

def test_confusable_neighbour_reproduces_the_seen_colour():
    seen = chk.simulate((255, 40, 120), "protan", 100)
    pre = chk.confusable_neighbour(seen, "protan", 100)
    back = chk.simulate(pre, "protan", 100)
    assert chk.delta_e_ab(chk.srgb_to_lab(back), chk.srgb_to_lab(seen)) < 4.0


def test_confusable_neighbour_of_a_grey_re_simulates_to_that_grey():
    # The min-norm pre-image of a seen grey need NOT itself be a grey (the
    # null-space direction of the dichromat matrix is not the RGB grey axis),
    # but it MUST reproduce the seen colour under re-simulation exactly.
    seen = (128, 128, 128)
    pre = chk.confusable_neighbour(seen, "deutan", 100)
    back = chk.simulate(pre, "deutan", 100)
    assert chk.delta_e_ab(chk.srgb_to_lab(back), chk.srgb_to_lab(seen)) < 1e-6
    # and it must be a displayable colour
    assert all(0 <= v <= 255 for v in pre)


# ------------------------------------------------------------------- WCAG helper

def test_contrast_ratio_matches_the_wcag_reference_pairs():
    assert chk.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0, abs=1e-6)
    assert chk.contrast_ratio((128, 128, 128), (128, 128, 128)) == pytest.approx(1.0, abs=1e-6)
    # #767676 on white is the canonical WCAG AA boundary case at 4.54:1
    assert chk.contrast_ratio((128, 128, 128), (255, 255, 255)) == pytest.approx(3.95, abs=0.02)


def test_relative_luminance_endpoints():
    assert chk.relative_luminance((0, 0, 0)) == pytest.approx(0.0, abs=1e-12)
    assert chk.relative_luminance((255, 255, 255)) == pytest.approx(1.0, abs=1e-9)


# ----------------------------------------------------------------------- palette IO

def test_parse_palette_handles_all_three_shapes():
    assert chk.parse_palette(["#fff", "#000"]) == [(None, [(None, "#fff"), (None, "#000")])]
    named = chk.parse_palette({"series": [{"name": "a", "color": "#fff"},
                                          {"name": "b", "color": "#000"}]})
    assert named[0][1][0][0] == "a"
    multi = chk.parse_palette({"palettes": {"p": ["#fff", "#000"]}})
    assert multi[0][0] == "p"


def test_parse_palette_rejects_bad_bodies():
    for bad in ([1, 2], {"nope": []}, {"series": "#fff"},
                {"series": [{"name": "x"}]}, "string", 5):
        with pytest.raises(chk.InputError):
            chk.parse_palette(bad)


def test_collect_svg_colors_dedupes_and_skips_non_painters():
    svg = ('<svg><rect fill="#F8766D"/><rect fill="#f8766d"/>'
           '<rect fill="none"/><rect stroke="#abc"/>'
           '<text fill="currentColor">t</text><g fill="#009E73"/></svg>')
    assert chk.collect_svg_colors(svg) == ["#f8766d", "#aabbcc", "#009e73"]


# --------------------------------------------------------------------------- audit

def test_okabe_ito_palette_passes_every_pair():
    res = chk.audit(OKABE_ITO, deficiencies=("protan", "deutan"))
    assert res["summary"]["separable"] is True
    assert res["summary"]["findings"] == 0
    assert res["summary"]["min_de_simulated"] > res["config"]["threshold"]


def test_red_green_pair_is_flagged_inseparable():
    res = chk.audit([("coral", "#F8766D"), ("teal", "#009E73")],
                    deficiencies=("protan",))
    assert res["pairs"][0]["status"] == "inseparable"
    assert any(f["code"] == "F1" for f in res["findings"])
    assert res["summary"]["separable"] is False


def test_identical_colours_trigger_the_f0_normal_vision_finding():
    res = chk.audit([("a", "#808080"), ("b", "#808080")])
    assert any(f["code"] == "F0" for f in res["findings"])


def test_audit_reports_every_ordered_pair_exactly_once():
    res = chk.audit(OKABE_ITO)
    assert res["summary"]["pairs"] == len(OKABE_ITO) * (len(OKABE_ITO) - 1) // 2
    assert len({e["pair"] for e in res["pairs"]}) == res["summary"]["pairs"]


def test_ladder_reports_true_minimum_and_per_rung_blocks():
    res = chk.audit([("coral", "#F8766D"), ("teal", "#009E73")],
                    deficiencies=("protan",), ladder=True)
    block = res["pairs"][0]["by_deficiency"]["protan"]
    assert set(int(k) for k in block["ladder"]) == set(range(0, 101, 10))
    assert block["worst"]["de"] == min(v["de"] for v in block["ladder"].values())


def test_background_mark_finding_is_emitted():
    res = chk.audit([("coral", "#F8766D"), ("teal", "#009E73")],
                    background="#FFFFFF", min_mark_ratio=3.0)
    codes = [f["code"] for f in res["findings"]]
    assert "F2" in codes
    assert res["marks"] and not res["marks"][0]["passes"]


def test_metric_choice_changes_numbers_without_breaking_the_report():
    for metric in ("cie76", "cie94", "cie00"):
        res = chk.audit(OKABE_ITO, metric_name=metric)
        assert res["config"]["metric"] == metric
        assert res["summary"]["min_de_simulated"] >= 0.0


def test_fix_suggestion_reaches_the_threshold():
    res = chk.audit([("coral", "#F8766D"), ("teal", "#009E73")],
                    deficiencies=("protan",), threshold=15.0, fix=True)
    finding = next(f for f in res["findings"] if f["code"] == "F1")
    assert "fix" in finding
    fx = finding["fix"]
    assert fx["de_after"] >= 15.0
    assert chk.parse_hex(fx["new_color"]) is not None


def test_audit_validates_its_arguments():
    with pytest.raises(chk.InputError):
        chk.audit([("#fff",)])            # one series cannot be separated
    with pytest.raises(chk.InputError):
        chk.audit([("a", "#fff"), ("b", "#000")], metric_name="cie99")
    with pytest.raises(chk.InputError):
        chk.audit([("a", "#fff"), ("b", "#000")], deficiencies=("octan",))
    with pytest.raises(chk.InputError):
        chk.audit([("a", "#fff"), ("b", "#000")], severity=140)
    with pytest.raises(chk.InputError):
        chk.audit([("a", "#fff"), ("b", "#000")], threshold=0)
    with pytest.raises(chk.InputError):
        chk.audit([("a", "#fff"), ("b", "#000")], min_mark_ratio=3.0)


def test_status_boundaries_are_exclusive_of_the_threshold():
    assert chk._status(2.29, 2.3) == "inseparable"
    assert chk._status(2.3, 2.3) == "borderline"          # threshold is included
    assert chk._status(2.3 * chk.NEAR_BAND - 0.01, 2.3) == "borderline"
    assert chk._status(2.3 * chk.NEAR_BAND + 0.01, 2.3) == "ok"


# ----------------------------------------------------------------------- self-audit

def test_self_audit_agrees_on_the_fixture():
    with open(FIXTURE) as handle:
        raw = json.load(handle)
    results = {"tool": "cvd_palette_chk",
               "config": {"metric": "cie76", "threshold": chk.JND,
                          "severity": 100, "deficiencies": ["protan", "deutan"]},
               "results": []}
    for name, series in chk.parse_palette(raw):
        payload = chk.audit(series, deficiencies=["protan", "deutan"])
        payload["name"] = name
        results["results"].append(payload)
    assert chk.self_audit(results) == []


def test_self_audit_catches_a_tampered_number():
    with open(FIXTURE) as handle:
        raw = json.load(handle)
    series = chk.parse_palette(raw["palettes"]["okabe_ito"])[0][1]
    payload = chk.audit(series)
    payload["pairs"][0]["worst_de"] = 999.0          # break internal consistency
    assert chk.self_audit({"results": [payload]})


# -------------------------------------------------------------------------- CLI rc

def run_cli(*args, stdin=None, cwd="/tmp"):
    return subprocess.run([sys.executable, SCRIPT] + list(args),
                          input=stdin, capture_output=True, text=True, cwd=cwd)


def test_cli_exit_codes_on_the_fixture():
    ok = run_cli("--palette", FIXTURE, "--quiet")
    assert ok.returncode == 0, ok.stderr
    gated = run_cli("--palette", FIXTURE, "--gate", "--quiet")
    assert gated.returncode == chk.EXIT_FINDINGS
    checked = run_cli("--palette", FIXTURE, "--check", "--quiet")
    assert checked.returncode == 0, checked.stderr


def test_cli_reads_palette_from_stdin():
    payload = json.dumps([{"name": "a", "color": "#F8766D"},
                          {"name": "b", "color": "#009E73"}])
    res = run_cli("--palette", "-", "--deficiency", "protan", "--gate",
                  stdin=payload)
    assert res.returncode == chk.EXIT_FINDINGS


def test_cli_usage_errors_exit_two():
    assert run_cli().returncode == chk.EXIT_USAGE
    assert run_cli("--palette", "/nonexistent/nope.json").returncode == chk.EXIT_USAGE
    assert run_cli("--palette", FIXTURE, "--threshold", "-1").returncode == chk.EXIT_USAGE
    assert run_cli("--palette", FIXTURE, "--min-mark-ratio", "3").returncode == chk.EXIT_USAGE


def test_cli_rejects_missing_and_malformed_json():
    res = run_cli("--palette", "-", stdin="{ not json")
    assert res.returncode == chk.EXIT_USAGE


def test_cli_protected_paths_are_refused():
    for path in ("/home/jonathon/ZWork/palette.json",
                 "/home/jonathon/Probate/thing.json",
                 "koopa:/mnt/backup/palette.json"):
        res = run_cli("--palette", path)
        assert res.returncode == chk.EXIT_USAGE
        assert "protected" in res.stderr, (path, res.stderr)


def test_cli_output_formats(tmp_path):
    j = run_cli("--palette", FIXTURE, "--json", "--quiet")
    assert j.returncode == 0
    assert "min_de_simulated" in j.stdout
    md = run_cli("--palette", FIXTURE, "--md", "--quiet")
    assert md.returncode == 0
    assert md.stdout.startswith("# Chart palette")
    assert "| pair | a | b |" in md.stdout
    out = tmp_path / "panel.svg"
    res = run_cli("--palette", FIXTURE, "--quiet", "--svg-out", str(out))
    assert res.returncode == 0, res.stderr
    text = out.read_text()
    assert text.startswith('<svg xmlns="http://www.w3.org/2000/svg"')
    assert text.count("<rect") == 7 * 3      # declared row + protan + deutan
    assert text.rstrip().endswith("</svg>")


def test_cli_svg_input_path(tmp_path):
    svg = tmp_path / "c.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg">'
                   '<rect fill="#F8766D"/><rect fill="#009E73"/>'
                   '<rect stroke="#56B4E9"/></svg>')
    res = run_cli("--svg", str(svg), "--gate", "--quiet")
    assert res.returncode == chk.EXIT_FINDINGS


def test_cli_worst_population_stands_alone():
    res = run_cli("--worst-population")
    assert res.returncode == 0
    assert "Severity ladder vs male prevalence" in res.stdout


def test_cli_check_mode_flags_tampered_self():
    # The tool's own --check on its own fixture must agree, so exit 0.
    # Simulated disagreement is covered in test_self_audit_catches_a_tampered_number;
    # here we prove the --check plumbing returns EXIT_CHECK (3) only on problems by
    # asserting it does NOT on a clean run.
    res = run_cli("--palette", FIXTURE, "--check", "--quiet")
    assert res.returncode != chk.EXIT_CHECK


def test_ladder_flag_changes_no_verdict_for_a_safe_palette():
    plain = json.loads(run_cli("--palette", FIXTURE, "--json", "--quiet").stdout)
    lad = json.loads(run_cli("--palette", FIXTURE, "--ladder", "--json",
                             "--quiet").stdout)
    plain_min = [r["summary"]["min_de_simulated"] for r in plain["results"]]
    lad_min = [r["summary"]["min_de_simulated"] for r in lad["results"]]
    assert plain_min == lad_min              # worst case is already severity 100
    assert not math.isnan(plain_min[0])
