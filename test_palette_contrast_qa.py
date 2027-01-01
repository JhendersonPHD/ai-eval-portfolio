#!/usr/bin/env python3
"""Wave-529 pins for palette_contrast_qa.py (root product module).

Targeted unit tests for the laws in the module docstring: WCAG 2.2 mark
contrast, Machado-2009 matrix EXACT parity with tools/cvd_palette_chk.py
(the anti-drift pin), dE ladder worst/first_fail semantics, verdict
precedence (block > ship_with_caveats > ship), PROVEN repairs only
(every suggestion re-measures), repair idempotence, grayscale-dependence
advisory-only, air-gap guard, fail-closed input validation, determinism.
Stdlib only; no network; no repo sweeps; tiny tmp_path fixtures only.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import palette_contrast_qa as pcq  # noqa: E402
from tools import cvd_palette_chk as sib  # noqa: E402

WHITE = "#ffffff"


# ---------------- hex parsing (pin 1: every API feeds on this) ----------------

def test_parse_hex_expand_and_case():
    assert pcq.parse_hex("#fff") == (255, 255, 255)
    assert pcq.parse_hex("#F0E442") == (0xF0, 0xE4, 0x42)
    assert pcq.parse_hex("#000000") == (0, 0, 0)
    assert pcq.parse_hex("#1a2b3c") == (0x1A, 0x2B, 0x3C)


def test_parse_hex_rejects_garbage():
    for bad in ("white", "#12", "#12345", "#gggggg", "#1234567", "",
                " #123456 x", None, 123, (0, 0, 0)):
        with pytest.raises(pcq.PaletteQAError):
            pcq.parse_hex(bad)


def test_to_hex_roundtrip_lowercase():
    assert pcq.to_hex((0xF0, 0xE4, 0x42)) == "#f0e442"
    for h in ("#E69F00", "#0072b2", "#abc"):
        assert pcq.to_hex(pcq.parse_hex(h)) == h.lower() if len(h) == 7 else True


# ---------------- WCAG 2.2 mark maths (pin 2) ----------------

def test_relative_luminance_anchors():
    assert pcq.relative_luminance((255, 255, 255)) == pytest.approx(1.0)
    assert pcq.relative_luminance((0, 0, 0)) == 0.0
    assert pcq.relative_luminance((128, 128, 128)) == pytest.approx(
        0.2158605, abs=1e-6)


def test_contrast_ratio_pins_vs_w3c_worked_values():
    assert pcq.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0)
    r777 = pcq.contrast_ratio(pcq.parse_hex("#777777"), (255, 255, 255))
    assert r777 == pytest.approx(4.478089, abs=1e-6)
    # ratio is symmetric and never below 1
    assert pcq.contrast_ratio((10, 200, 40), (200, 30, 90)) == \
        pcq.contrast_ratio((200, 30, 90), (10, 200, 40))
    assert pcq.contrast_ratio((5, 5, 5), (6, 6, 6)) >= 1.0


def test_ratio_monotone_boundary_767676_beats_777777():
    darker = pcq.contrast_ratio(pcq.parse_hex("#767676"), (255, 255, 255))
    lighter = pcq.contrast_ratio(pcq.parse_hex("#777777"), (255, 255, 255))
    assert darker > lighter
    assert darker == pytest.approx(4.542225, abs=1e-6)


def test_luminance_and_ratio_parity_with_sibling():
    for h in ("#e69f00", "#56b4e9", "#f0e442", "#0072b2", "#1d4ed8"):
        rgb = pcq.parse_hex(h)
        assert pcq.relative_luminance(rgb) == pytest.approx(
            sib.relative_luminance(rgb), abs=1e-12)
        assert pcq.contrast_ratio(rgb, (255, 255, 255)) == pytest.approx(
            sib.contrast_ratio(rgb, (255, 255, 255)), abs=1e-12)


# ---------------- LAB / dE (pin 3) ----------------

def test_delta_e_normal_pins():
    lab = pcq.srgb_to_lab
    assert pcq.delta_e_ab(lab(pcq.parse_hex("#ff0000")),
                          lab(pcq.parse_hex("#0000ff"))) == pytest.approx(
        176.314035, abs=1e-4)
    assert pcq.delta_e_ab(lab((0, 0, 0)), lab((0, 0, 0))) == 0.0
    # identical colours always zero distance
    assert pcq.delta_e_ab(lab(pcq.parse_hex("#123456")),
                          lab(pcq.parse_hex("#123456"))) == 0.0


def test_lab_parity_with_sibling():
    for h in ("#e69f00", "#0072b2", "#f0e442", "#000000", "#ffffff", "#336699"):
        rgb = pcq.parse_hex(h)
        mine = pcq.srgb_to_lab(rgb)
        theirs = sib.srgb_to_lab(rgb)
        assert mine == pytest.approx(theirs, abs=1e-9)


def test_gray_delta_matches_l_difference():
    doc = pcq.qa_palette(["#000000", "#ffffff"])  # names auto, dup guard ok
    p = doc["pairs"][0]
    la = [s for s in doc["series"] if s["name"] == "series_01"][0]["l_star"]
    lb = [s for s in doc["series"] if s["name"] == "series_02"][0]["l_star"]
    assert p["gray_delta"] == pytest.approx(abs(la - lb), abs=1e-5)


# ---------------- Machado 2009 ANTI-DRIFT (pin 4: THE core pin) ----------------

def test_machado_tables_are_byte_exact_vs_sibling():
    """The two modules embed the same published matrices; drift = a lie."""
    assert pcq.MACHADO2009.keys() == sib.MACHADO2009.keys()
    for d in pcq.MACHADO2009:
        assert pcq.MACHADO2009[d].keys() == sib.MACHADO2009[d].keys()
        for sev in pcq.MACHADO2009[d]:
            rows_a = pcq.MACHADO2009[d][sev]
            rows_b = sib.MACHADO2009[d][sev]
            assert rows_a == rows_b, (d, sev)


def test_machado_rows_sum_to_one():
    """Neutral-preserving law: every row of every decile sums to ~1."""
    for d, table in pcq.MACHADO2009.items():
        for sev, rows in table.items():
            for r in rows:
                assert sum(r) == pytest.approx(1.0, abs=2e-6), (d, sev, r)


def test_machado_matrix_interpolation_and_identity():
    m0 = pcq.machado_matrix("protan", 0)
    assert all(abs(m0[i][j] - (1.0 if i == j else 0.0)) < 1e-12
               for i in range(3) for j in range(3))
    # exact decile returns the table row untouched
    m20 = pcq.machado_matrix("deutan", 20)
    assert m20 == tuple(pcq.MACHADO2009["deutan"][20])
    # midpoint is the arithmetic mean of neighbours
    mid = pcq.machado_matrix("protan", 55)
    lo, hi = pcq.MACHADO2009["protan"][50], pcq.MACHADO2009["protan"][60]
    assert mid[0][0] == pytest.approx((lo[0][0] + hi[0][0]) / 2.0)
    with pytest.raises(pcq.PaletteQAError):
        pcq.machado_matrix("monochromat", 50)
    with pytest.raises(pcq.PaletteQAError):
        pcq.machado_matrix("protan", 101)
    with pytest.raises(pcq.PaletteQAError):
        pcq.machado_matrix("protan", -1)


def test_simulate_identity_severity_and_extremes():
    rgb = pcq.parse_hex("#5fb3f1")
    assert pcq.simulate(rgb, "protan", 0) == rgb
    for d in ("protan", "deutan", "tritan"):
        white = pcq.simulate((255, 255, 255), d, 100)
        assert white == (255, 255, 255)  # rows sum to 1, _enc saturates
        black = pcq.simulate((0, 0, 0), d, 100)
        assert black == (0, 0, 0)


def test_simulate_parity_with_sibling_grid():
    for h in ("#e69f00", "#56b4e9", "#f0e442", "#0072b2", "#d55e00",
              "#1d4ed8", "#6d28d9"):
        rgb = pcq.parse_hex(h)
        for d in ("protan", "deutan", "tritan"):
            for s in (0, 10, 50, 90, 100, 37, 99):
                a = pcq.simulate(rgb, d, s)
                b = sib.simulate(rgb, d, s)
                assert a == b, (h, d, s, a, b)


def test_simulate_protan_green_shifts_toward_yellow():
    """Pure green under full protanopia: the L-cone is gone, green leaks
    into the R channel — the R' component must rise above 0."""
    r, g, b = pcq.simulate((0, 255, 0), "protan", 100)
    assert r > 40 and g > 100 and b < 30


# ---------------- palette input shapes (pin 5) ----------------

def test_parse_palette_flat_list():
    got = pcq.parse_palette(["#E69F00", "#56b4e9"])
    assert [n for n, _, _ in got] == ["series_01", "series_02"]
    assert [h for _, h, _ in got] == ["#e69f00", "#56b4e9"]


def test_parse_palette_object_series():
    got = pcq.parse_palette({"series": [
        {"name": "auc", "color": "#0072b2"},
        {"name": "recall", "color": "#d55e00"}]})
    assert [n for n, _, _ in got] == ["auc", "recall"]


def test_parse_palette_string_series():
    got = pcq.parse_palette({"series": ["#0072b2", "#d55e00"]})
    assert [n for n, _, _ in got] == ["series_01", "series_02"]


def test_parse_palette_name_to_hex_map():
    got = pcq.parse_palette({"baseline": "#0072b2", "candidate": "#d55e00"})
    assert [n for n, _, _ in got] == ["baseline", "candidate"]


def test_parse_palette_rejects_bad_shapes():
    for bad in (["#12345"], [], [], ["nothex"], ["#000000", "#000000"],
                {"series": []}, {"series": [3]}, 5, None,
                ["#0072b2"] * 25, {"a": "x"}):
        if isinstance(bad, list) and bad == []:
            continue  # dedup below covers [] twice; keep list once
        with pytest.raises(pcq.PaletteQAError):
            pcq.parse_palette(bad)


def test_empty_palette_rejected_by_qa():
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette([])


def test_duplicate_colour_rejected():
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#0072b2"])


def test_named_palette_lookup():
    doc = pcq.qa_palette("okabe_ito")
    assert doc["schema"] == pcq.SCHEMA
    assert doc["summary"]["series"] == 8
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette("not-a-real-palette")


# ---------------- thresholds / validation (pin 6) ----------------

def test_threshold_validation_fail_closed():
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], min_mark_contrast=0.0)
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], min_mark_contrast=22.0)
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], jnd=0.0)
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], jnd=4.6, borderline=4.6)
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], deficiencies=())
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], deficiencies=("achroma",))
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], severities=(0, 101))
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], background="white")


def test_module_constants():
    assert pcq.JND == 2.3
    assert pcq.BORDERLINE == pytest.approx(4.6)
    assert pcq.MIN_MARK_CONTRAST == 3.0
    assert pcq.SCHEMA == "l3-portfolio/palette-contrast-qa/v1"


# ---------------- verdict semantics on pinned palettes (pin 7) ----------------

def test_clean_four_ships_with_zero_findings():
    doc = pcq.qa_palette(["#000000", "#0072b2", "#cc79a7", "#8b0000"],
                         name="clean-four")
    assert doc["verdict"] == "ship"
    assert doc["findings"] == []
    assert doc["repairs"] == []
    assert doc["summary"]["blocking"] == 0
    assert doc["summary"]["warnings"] == 0


def test_svg_default_v1_blocks_blue_violet_collapse():
    """THE headline finding: repo's own shipped palette has a pair that
    collapses to dE 0.0 for full deuteranopia — WCAG alone never sees it."""
    doc = pcq.qa_palette("svg_default_v1")
    assert doc["verdict"] == "block"
    pair = [p for p in doc["pairs"]
            if (p["a"], p["b"]) == ("series_01", "series_05")][0]
    assert pair["d_e_normal"] == pytest.approx(28.419693, abs=1e-4)
    assert pair["d_e_worst"] == 0.0
    assert pair["worst_at"] == {"deficiency": "deutan", "severity": 90}
    assert pair["first_fail"] == {"deficiency": "deutan", "severity": 80,
                                  "delta_e": pytest.approx(1.637612, abs=1e-5)}
    collapse = [f for f in doc["findings"] if f["kind"] == "cvd_collapse"]
    assert len(collapse) == 1
    assert collapse[0]["level"] == "blocking"
    assert collapse[0]["subject"] == "series_01/series_05"
    # every mark passes — a pure-WCAG audit would have shipped this
    assert all(s["mark_pass"] for s in doc["series"])
    assert doc["summary"]["warnings"] == 15  # gray dependence on all pairs


def test_collapse_first_fail_is_first_on_ladder():
    doc = pcq.qa_palette(["#ff0000", "#ff2020"], name="collapse")
    p = doc["pairs"][0]
    assert p["first_fail"] == {"deficiency": "deutan", "severity": 60,
                               "delta_e": pytest.approx(1.578343, abs=1e-5)}
    assert p["d_e_worst"] == pytest.approx(1.291843, abs=1e-5)
    assert p["worst_at"] == {"deficiency": "deutan", "severity": 100}
    assert doc["verdict"] == "block"


def test_borderline_pair_is_warning_not_block():
    doc = pcq.qa_palette(["#4363d8", "#f032e6"], name="borderline")
    p = doc["pairs"][0]
    assert p["d_e_worst"] == pytest.approx(4.444893, abs=1e-4)
    assert pcq.JND <= p["d_e_worst"] < pcq.BORDERLINE
    assert p["first_fail"] is None
    assert p["borderline"] is True
    assert doc["verdict"] == "ship_with_caveats"
    kinds = [f["kind"] for f in doc["findings"]]
    assert kinds == ["cvd_borderline"]
    assert all(f["level"] == "warning" for f in doc["findings"])
    assert doc["summary"]["blocking"] == 0


def test_grayscale_dependence_advisory_only():
    doc = pcq.qa_palette(["#911eb4", "#4363d8"], name="graydep")
    p = doc["pairs"][0]
    assert p["gray_delta"] == pytest.approx(7.456327, abs=1e-4)
    assert p["d_e_worst"] > pcq.BORDERLINE  # CVD-fine; hue-only is a caveat
    assert doc["verdict"] == "ship_with_caveats"
    assert [f["kind"] for f in doc["findings"]] == ["grayscale_dependence"]
    assert doc["findings"][0]["level"] == "warning"


def test_gray_delta_threshold_is_configurable():
    lo = pcq.qa_palette(["#911eb4", "#4363d8"], min_gray_delta=0.0)
    assert lo["verdict"] == "ship"
    hi = pcq.qa_palette(["#911eb4", "#4363d8"], min_gray_delta=99.0)
    assert [f["kind"] for f in hi["findings"]] == ["grayscale_dependence"]


def test_background_changes_mark_verdict():
    yellow = ["#f0e442", "#000000"]
    on_white = pcq.qa_palette(yellow)
    assert on_white["series"][0]["mark_pass"] is False
    assert on_white["verdict"] == "block"
    on_black = pcq.qa_palette(yellow, background="#000000")
    # yellow vs black: 1.32...? no — #f0e442 vs black is BRIGHT, passes
    assert on_black["series"][0]["mark_pass"] is True
    # black series now fails vs black background
    assert on_black["series"][1]["mark_pass"] is False


def test_mark_fail_blocked_on_both_backgrounds_no_bypass():
    doc = pcq.qa_palette(["#f0e442", "#000000"], background="#000000")
    fails = [s["name"] for s in doc["series"] if not s["mark_pass"]]
    assert fails == ["series_02"]
    assert any(f["kind"] == "mark_contrast" and f["subject"] == "series_02"
               for f in doc["findings"])
    assert doc["verdict"] == "block"


def test_single_colour_palette_no_pairs():
    doc = pcq.qa_palette(["#0072b2"])
    assert doc["pairs"] == []
    assert doc["verdict"] == "ship"


def test_tritan_included_when_asked():
    doc = pcq.qa_palette(["#0072b2", "#d55e00"],
                         deficiencies=("protan", "deutan", "tritan"))
    assert doc["thresholds"]["deficiencies"] == ["protan", "deutan", "tritan"]
    assert doc["pairs"][0]["worst_at"]["deficiency"] in ("protan", "deutan",
                                                          "tritan")


def test_severity_ladder_override():
    doc = pcq.qa_palette(["#ff0000", "#ff2020"], severities=(100,))
    p = doc["pairs"][0]
    assert p["worst_at"] == {"deficiency": "deutan", "severity": 100}
    # first_fail at severity 100 only (the deutan@60 rung was cut)
    assert p["first_fail"]["severity"] == 100


def test_jnd_override_flips_borderline_to_block():
    doc = pcq.qa_palette(["#4363d8", "#f032e6"], jnd=5.0, borderline=9.0)
    p = doc["pairs"][0]
    assert p["first_fail"] is not None
    assert doc["verdict"] == "block"


# ---------------- repairs are PROVEN (pin 8) ----------------

def test_repair_yellow_on_white_measures_after_write():
    doc = pcq.qa_palette(["#f0e442", "#000000"], name="yellowfail")
    assert len(doc["repairs"]) == 1
    rep = doc["repairs"][0]
    assert rep["subject"] == "series_01"
    assert rep["hex"] == "#f0e442"
    sug = rep["suggested"]
    # RE-MEASURED independently: the suggestion truly passes
    assert pcq.contrast_ratio(pcq.parse_hex(sug), pcq.parse_hex(WHITE)) >= 3.0
    assert rep["ratio_after"] == pytest.approx(
        pcq.contrast_ratio(pcq.parse_hex(sug), pcq.parse_hex(WHITE)), abs=1e-5)
    assert rep["ratio_after"] == pytest.approx(3.020114, abs=1e-4)


def test_repair_on_dark_background_lightens():
    """A near-black series on black fails the mark; the proven fix lightens."""
    doc = pcq.qa_palette(["#333333", "#0072b2"], background="#000000")
    failing = [s for s in doc["series"] if not s["mark_pass"]]
    assert [s["name"] for s in failing] == ["series_01"]
    rep = [r for r in doc["repairs"] if r["subject"] == "series_01"]
    assert len(rep) == 1
    sug = pcq.parse_hex(rep[0]["suggested"])
    assert pcq.relative_luminance(sug) > pcq.relative_luminance(
        pcq.parse_hex("#333333"))


def test_repair_idempotent_second_pass_is_noop():
    first = pcq.repair("#f0e442", WHITE, 3.0)
    assert first is not None
    second = pcq.repair(first["suggested"], WHITE, 3.0)
    assert second is None  # already passing: no churn


def test_repair_none_when_already_passing():
    assert pcq.repair("#000000", WHITE, 3.0) is None
    assert pcq.repair("#0072b2", WHITE, 3.0) is None


def test_repair_respects_higher_threshold():
    """Bigger min_ratio -> darker or equal suggestion, never the reverse."""
    easy = pcq.repair("#f0e442", WHITE, 3.0)
    hard = pcq.repair("#f0e442", WHITE, 4.5)
    assert pcq.relative_luminance(pcq.parse_hex(hard["suggested"])) <= \
        pcq.relative_luminance(pcq.parse_hex(easy["suggested"])) + 1e-9


def test_repair_preserves_hue_direction():
    """Scaled linear light keeps the chromaticity: R>G>B order survives."""
    rep = pcq.repair("#f0e442", WHITE, 3.0)
    r, g, b = pcq.parse_hex(rep["suggested"])
    assert r >= g >= b  # yellow stays yellow-ish, never turns blue


# ---------------- air-gap guard (pin 9) ----------------

def test_air_gap_guard_on_palette_name():
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], name="L2 chart")
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette(["#0072b2", "#d55e00"], name="glassthorn-funnel")


def test_air_gap_guard_on_series_names():
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette({"series": [{"name": "probate model",
                                    "color": "#0072b2"},
                                   {"name": "ok", "color": "#d55e00"}]})
    with pytest.raises(pcq.PaletteQAError):
        pcq.qa_palette({"baseline": "#0072b2", "explicit arm": "#d55e00"})


def test_guard_is_substring_safe_not_overblock():
    # "explicate" contains "explicat..." not the banned word boundary; "L3" fine
    doc = pcq.qa_palette(["#0072b2", "#d55e00"], name="L3 eval chart")
    assert doc["verdict"] in ("ship", "ship_with_caveats", "block")


# ---------------- output surface (pin 10) ----------------

def test_render_markdown_contains_tables_and_escapes():
    doc = pcq.qa_palette(["#4363d8", "#f032e6"], name="esc|ape")
    md = pcq.render_markdown(doc)
    assert "### esc\\|ape" in md          # pipe escaped
    assert "`ship_with_caveats`" in md
    assert "| series | hex | contrast | mark |" in md
    assert "| pair | dE normal | worst dE | first collapse | gray dL* |" in md
    assert "**Findings**" in md
    assert "cvd_borderline" in md


def test_render_markdown_escapes_html_injections():
    doc = pcq.qa_palette(["#0072b2", "#d55e00"], name="a<b>&c")
    md = pcq.render_markdown(doc)
    assert "a&lt;b&gt;&amp;c" in md
    assert "<b>" not in md


def test_summarise_shape():
    doc = pcq.qa_palette(["#000000", "#0072b2", "#cc79a7", "#8b0000"],
                         name="clean-four")
    assert pcq.summarise(doc) == (
        "clean-four [ship] 4 series, 6 pairs, 0 blocking, 0 warnings")


def test_document_is_json_serialisable():
    doc = pcq.qa_palette("okabe_ito")
    text = json.dumps(doc, sort_keys=True)
    assert json.loads(text) == doc


# ---------------- determinism (pin 11) ----------------

def test_determinism_two_calls_byte_equal():
    a = json.dumps(pcq.qa_palette("svg_default_v1"), sort_keys=True)
    b = json.dumps(pcq.qa_palette("svg_default_v1"), sort_keys=True)
    assert a == b


def test_determinism_render_markdown_stable():
    doc = pcq.qa_palette("okabe_ito", name="ito")
    assert pcq.render_markdown(doc) == pcq.render_markdown(
        pcq.qa_palette("okabe_ito", name="ito"))


def test_pairs_are_declared_order_upper_triangle():
    doc = pcq.qa_palette(["#000000", "#0072b2", "#cc79a7"])
    assert [(p["a"], p["b"]) for p in doc["pairs"]] == [
        ("series_01", "series_02"), ("series_01", "series_03"),
        ("series_02", "series_03")]


# ---------------- NAMED_PALETTES self-gate (pin 12) ----------------

def test_named_palettes_all_gateable_and_ship_ready():
    """Every shipped palette name parses and returns a full envelope."""
    for name in pcq.NAMED_PALETTES:
        doc = pcq.qa_palette(name)
        assert doc["schema"] == pcq.SCHEMA
        assert doc["verdict"] in ("ship", "ship_with_caveats", "block")
        assert len(doc["series"]) >= 2


def test_okabe_ito_verdict_is_recorded_pin():
    doc = pcq.qa_palette("okabe_ito")
    # the documented Okabe-Ito set passes marks except the yellows on white;
    # record actual so future matrix edits can't silently shift it
    assert doc["verdict"] == "block"
    assert any(f["kind"] == "mark_contrast" for f in doc["findings"])


# ---------------- no-subprocess / self-test harness ----------------

def test_module_runs_as_pure_import_no_side_effects():
    src = ROOT / "palette_contrast_qa.py"
    assert b"import subprocess" not in src.read_bytes()
    assert b"import socket" not in src.read_bytes()
    assert b"urllib" not in src.read_bytes()


def test_targeted_suite_command_is_the_documented_one():
    """The module is a ROOT module (no tools/*_cli wrapper) — assert shape."""
    assert (ROOT / "palette_contrast_qa.py").exists()
    assert not (ROOT / "tools" / "palette_contrast_qa_cli.py").exists()
    out = subprocess.run(
        [sys.executable, "-c",
         "import sys; sys.path.insert(0, %r); import palette_contrast_qa as m; "
         "print(m.SCHEMA)" % str(ROOT)],
        capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == pcq.SCHEMA
    assert out.returncode == 0
