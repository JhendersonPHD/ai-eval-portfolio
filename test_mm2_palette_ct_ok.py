"""test_mm2_palette_ct_ok.py — Wave 572 (mm2) unit tests.

Targeted run only:
    pytest --noconftest -q test_mm2_palette_ct_ok.py

Behaviour pinned per law: same-grey collision under either transform
(PC01), dark-to-light order flipping between the two transforms (PC02),
the marginal band between the floors (PC03), the vacuous one-colour
palette (PC04) — plus exactness of the sRGB axis, the no-forked-
linearisation invariant against ``palette_contrast_qa``, threshold
validation, every accepted input shape, the file reader's refusals, the
JSON payload, determinism, and the CLI rc table.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from fractions import Fraction

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import palette_contrast_qa as P  # noqa: E402
import mm2_palette_ct_ok as M  # noqa: E402

REPO = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(REPO, "mm2_palette_ct_ok.py")

# Real palettes, measured 2027-01-02.
OKABE_ITO = ["#000000", "#E69F00", "#56B4E9", "#009E73", "#F0E442",
             "#0072B2", "#D55E00", "#CC79A7"]
VIRIDIS4 = ["#440154", "#31688e", "#35b779", "#fde725"]


def run(*args):
    return subprocess.run([sys.executable, MODULE, *args],
                          capture_output=True, text=True, cwd=REPO)


def codes(report):
    return [f.code for f in report.findings]


def pair_codes(report, name_a, name_b):
    return [f.code for f in report.findings if f.pair == (name_a, name_b)]


def entry(hexv, name=None):
    return (name or hexv, hexv.lower(), P.parse_hex(hexv))


def row(hex_a, hex_b):
    return M.analyse_pair(entry(hex_a), entry(hex_b))


def grade(*hexes, **kw):
    return M.grade_json(list(hexes), **kw)


# ------------------------------------------------------------ the transforms
def test_srgb_axis_is_exact_rational_arithmetic():
    assert M.grey_srgb((0, 0, 0)) == Fraction(0)
    assert M.grey_srgb((255, 255, 255)) == Fraction(1)
    # coefficients sum to 1, so a neutral grey is its own channel value
    assert sum(M.COEF) == Fraction(1)
    assert M.grey_srgb((128, 128, 128)) == Fraction(128, 255)
    assert isinstance(M.grey_srgb((1, 2, 3)), Fraction)


def test_srgb_axis_is_the_encoded_channel_dot_product():
    for hexv in ("#E69F00", "#56B4E9", "#123456", "#c0ffee"):
        rgb = P.parse_hex(hexv)
        assert M.grey_srgb(rgb) == (M.COEF[0] * Fraction(rgb[0], 255)
                                    + M.COEF[1] * Fraction(rgb[1], 255)
                                    + M.COEF[2] * Fraction(rgb[2], 255))
    # ...which is NOT the linear-light dot product: the two axes differ
    assert M.grey_srgb(P.parse_hex("#808080")) != M.grey_linear(
        P.parse_hex("#808080"))


def test_srgb_axis_agrees_with_the_measured_browser_grey():
    # Chromium 149.0.7827.0, filter: grayscale(1), screenshot read back:
    # measured grey vs 0.2126R+0.7152G+0.0722B on the encoded channels.
    measured = {"#E69F00": 163, "#56B4E9": 164, "#009E73": 121,
                "#0072B2": 94, "#F0E442": 219, "#D55E00": 113,
                "#CC79A7": 142, "#2ca02c": 127, "#1f77b4": 105,
                "#440154": 21, "#fde725": 222, "#000000": 0,
                "#ffffff": 255, "#808080": 128, "#ff0000": 54,
                "#00ff00": 182, "#123456": 47, "#c0ffee": 240}
    for hexv, got in measured.items():
        predicted = float(M.grey_srgb(P.parse_hex(hexv))) * 255
        assert abs(predicted - got) < 1, (hexv, predicted, got)


def test_linear_axis_does_not_fork_the_incumbent_linearisation():
    for hexv in ("#E69F00", "#56B4E9", "#808080", "#000000", "#ffffff"):
        rgb = P.parse_hex(hexv)
        assert M.grey_linear(rgb) == P.relative_luminance(rgb)
        other = P.parse_hex("#123456" if hexv != "#123456" else "#c0ffee")
        assert M.grey_ratio(M.grey_linear(rgb),
                            M.grey_linear(other)) == P.contrast_ratio(rgb,
                                                                      other)


def test_grey_ratio_is_symmetric_exact_and_21_at_the_extremes():
    assert M.grey_ratio(Fraction(0), Fraction(1)) == Fraction(21)
    assert M.grey_ratio(Fraction(1), Fraction(0)) == Fraction(21)
    a, b = Fraction(1, 4), Fraction(3, 4)
    assert M.grey_ratio(a, b) == M.grey_ratio(b, a)
    assert isinstance(M.grey_ratio(a, b), Fraction)
    # a float argument yields a float, so callers keep their own type
    assert isinstance(M.grey_ratio(0.0, 1.0), float)
    assert M.grey_ratio(0.0, 1.0) == pytest.approx(21.0)


@pytest.mark.parametrize("bad", [(1, 2), (1, 2, 3, 4), (1.0, 2, 3),
                                 (True, 2, 3), (-1, 2, 3), (256, 2, 3)])
def test_grey_srgb_rejects_malformed_channels(bad):
    with pytest.raises(M.PaletteCTError):
        M.grey_srgb(bad)


# ------------------------------------------------------------------- PC01
def test_pc01_fires_when_either_axis_collides():
    rep = grade("#E69F00", "#56B4E9")
    assert pair_codes(rep, "series_01", "series_02") == [
        "PC01_grey_collision", "PC02_rank_inversion"]
    assert len(rep.errors) == 1


def test_pc01_fires_on_an_srgb_only_collision_the_print_axis_survives():
    r = row("#003333", "#6600ff")
    assert float(r.ratio_srgb) == pytest.approx(1.001158, abs=1e-6)
    assert r.ratio_linear == pytest.approx(1.977841, abs=1e-6)
    assert r.worst_axis == "srgb"
    rep = grade("#003333", "#6600ff")
    assert "PC01_grey_collision" in codes(rep)
    # W555's A1 floor is 1.9 on the linear axis, so it passes this pair
    assert r.ratio_linear > 1.9


def test_pc01_fires_on_a_linear_only_collision_the_screen_survives():
    r = row("#000000", "#000033")
    assert float(r.ratio_srgb) == pytest.approx(1.288800, abs=1e-6)
    assert r.ratio_linear == pytest.approx(1.047803, abs=1e-6)
    assert r.worst_axis == "linear"
    assert r.inverted is False
    assert codes(grade("#000000", "#000033")) == ["PC01_grey_collision"]


def test_worst_axis_names_the_smaller_ratio():
    assert row("#E69F00", "#56B4E9").worst_axis == "srgb"
    assert row("#000000", "#000033").worst_axis == "linear"
    assert row("#000000", "#ffffff").worst_ratio == Fraction(21)


# ------------------------------------------------------------------- PC02
def test_pc02_fires_alone_when_both_axes_separate_comfortably():
    r = row("#0000ff", "#333300")
    assert r.inverted is True
    assert float(r.ratio_srgb) > 1.9 and r.ratio_linear > 1.5
    rep = grade("#0000ff", "#333300")
    assert codes(rep) == ["PC02_rank_inversion"]
    assert rep.errors == [] and len(rep.warnings) == 1


def test_pc02_is_the_sign_flip_between_the_two_transforms():
    a, b = "#E69F00", "#56B4E9"
    # CSS grayscale: orange is the darker swatch; print grey: it is lighter
    assert (M.grey_srgb(P.parse_hex(a)) - M.grey_srgb(P.parse_hex(b))) < 0
    assert (M.grey_linear(P.parse_hex(a)) - M.grey_linear(P.parse_hex(b))) > 0
    assert row(a, b).inverted is True
    assert row("#000000", "#ffffff").inverted is False


def test_rank_order_flips_between_the_transforms_on_a_real_palette():
    rep = grade(*OKABE_ITO)
    assert rep.rank_srgb() != rep.rank_linear()
    assert rep.rank_srgb()[-3:] == ["series_02", "series_03", "series_05"]
    assert rep.rank_linear()[-3:] == ["series_03", "series_02", "series_05"]
    # both ranks are a permutation of the series, darkest first
    assert sorted(rep.rank_srgb()) == sorted(rep.rank_linear())


def test_rank_order_is_stable_on_a_monotone_ramp():
    rep = grade(*VIRIDIS4)
    assert rep.rank_srgb() == rep.rank_linear()
    assert rep.rank_srgb() == ["series_01", "series_02", "series_03",
                               "series_04"]
    assert codes(rep) == []


def test_rank_breaks_exact_grey_ties_by_name():
    # Two colours with the SAME CSS grey (ratio exactly 1) but different
    # print grey, so only the name tiebreak orders the sRGB axis.
    a, b = "#00185f", "#710000"
    r = row(a, b)
    assert r.ratio_srgb == Fraction(1)
    assert r.ratio_linear == pytest.approx(1.313484, abs=1e-6)
    assert r.inverted is False
    rep = M.grade_json({"z": a, "a": b})
    assert rep.rank_srgb() == ["a", "z"]
    assert rep.rank_linear() == ["z", "a"]
    assert codes(rep) == ["PC01_grey_collision"]


# ------------------------------------------------------------------- PC03
def test_pc03_is_the_band_between_the_floors():
    r = row("#E69F00", "#CC79A7")
    assert M.DEFAULT_HARD <= r.worst_ratio < M.DEFAULT_SOFT
    assert codes(grade("#E69F00", "#CC79A7")) == ["PC03_grey_weak"]


def test_floors_are_inclusive_lower_bounds():
    # a pair sitting exactly on the hard floor is not a collision
    r = row("#E69F00", "#CC79A7")
    assert r.inverted is False
    rep = M.grade_entries([entry("#E69F00"), entry("#CC79A7")],
                          hard=r.worst_ratio, soft=r.worst_ratio)
    assert codes(rep) == []
    # one hair above the floor convicts
    above = r.worst_ratio + Fraction(1, 10 ** 9)
    rep = M.grade_entries([entry("#E69F00"), entry("#CC79A7")],
                          hard=above, soft=above)
    assert codes(rep) == ["PC01_grey_collision"]


def test_pc03_supersedes_pc01_and_pc02_still_reports():
    rep = grade("#E69F00", "#56B4E9")
    assert "PC03_grey_weak" not in codes(rep)
    assert rep.findings[0].severity == "error"


# ------------------------------------------------------------------- PC04
def test_pc04_marks_a_vacuous_single_colour_palette():
    rep = grade("#1f6feb")
    assert codes(rep) == ["PC04_single_series"]
    assert rep.pairs == [] and rep.errors == [] and rep.warnings == []


def test_pc04_is_absent_once_a_second_series_exists():
    assert "PC04_single_series" not in codes(grade("#1f6feb", "#bf3989"))


# ------------------------------------------------------- thresholds & input
def test_every_pair_is_visited_exactly_once():
    rep = grade(*OKABE_ITO)
    assert len(rep.pairs) == len(OKABE_ITO) * (len(OKABE_ITO) - 1) // 2
    seen = {(p.name_a, p.name_b) for p in rep.pairs}
    assert len(seen) == len(rep.pairs)


def test_grade_entries_does_not_mutate_its_input():
    entries = [entry("#E69F00"), entry("#56B4E9")]
    before = list(entries)
    M.grade_entries(entries)
    assert entries == before


@pytest.mark.parametrize("hard,soft", [
    (1.25, 1.10),          # soft below hard
    (0.9, 1.25),           # below 1
    (True, 1.25),          # bool is not a number
    ("1.10", 1.25),        # string is not a number
    (float("nan"), 1.25),
    (float("inf"), 1.25),
])
def test_bad_thresholds_are_input_faults(hard, soft):
    with pytest.raises(M.PaletteCTError):
        grade("#E69F00", "#56B4E9", hard=hard, soft=soft)


def test_custom_floors_move_the_verdict():
    assert codes(grade("#E69F00", "#CC79A7")) == ["PC03_grey_weak"]
    assert codes(grade("#E69F00", "#CC79A7", hard=1.05, soft=1.10)) == []
    assert codes(grade("#E69F00", "#CC79A7", hard=1.2, soft=1.3)) == [
        "PC01_grey_collision"]


def test_fraction_thresholds_are_accepted():
    rep = grade("#E69F00", "#CC79A7", hard=Fraction(11, 10),
                soft=Fraction(5, 4))
    assert codes(rep) == ["PC03_grey_weak"]


def test_all_three_palette_shapes_parse():
    as_list = M.parse_entries(["#1f6feb", "#bf3989"])
    as_map = M.parse_entries({"leader": "#1f6feb", "challenger": "#bf3989"})
    as_doc = M.parse_entries({"series": [
        {"name": "leader", "color": "#1f6feb"},
        {"name": "challenger", "color": "#bf3989"}]})
    assert [e[1] for e in as_list] == ["#1f6feb", "#bf3989"]
    assert [e[0] for e in as_map] == ["leader", "challenger"]
    assert [e[0] for e in as_doc] == ["leader", "challenger"]
    assert [e[2] for e in as_doc] == [P.parse_hex("#1f6feb"),
                                      P.parse_hex("#bf3989")]


def test_shorthand_hex_is_normalised_by_the_incumbent_parser():
    assert M.parse_entries(["#abc"])[0][1] == "#aabbcc"


@pytest.mark.parametrize("bad", [
    "nope",                              # not a colour
    [],                                  # empty palette
    ["#1f6feb", "#1f6feb"],              # duplicate colour
    42,                                  # not a palette shape
    ["#%02x" % i for i in range(25)],    # over MAX_SERIES
])
def test_malformed_palettes_raise_one_error_type(bad):
    with pytest.raises(M.PaletteCTError):
        M.parse_entries(bad)


def test_incumbent_error_is_reraised_not_leaked():
    with pytest.raises(M.PaletteCTError):
        M.parse_entries(["#1f6feb", "#1f6feb"])
    assert issubclass(M.PaletteCTError, ValueError)


# ---------------------------------------------------------------- file input
def test_grade_file_reads_a_json_palette(tmp_path):
    path = tmp_path / "palette.json"
    path.write_text(json.dumps({"series": ["#E69F00", "#56B4E9"]}),
                    encoding="utf-8")
    rep = M.grade_file(str(path))
    assert pair_codes(rep, "series_01", "series_02") == [
        "PC01_grey_collision", "PC02_rank_inversion"]


def test_grade_file_rejects_a_banned_root():
    with pytest.raises(M.PaletteCTError, match="banned root"):
        M.grade_file("/home/jonathon/ZWork/anything.json")


def test_grade_file_wraps_a_missing_file(tmp_path):
    with pytest.raises(M.PaletteCTError, match="cannot stat"):
        M.grade_file(str(tmp_path / "absent.json"))


def test_grade_file_wraps_unparsable_json(tmp_path):
    path = tmp_path / "palette.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(M.PaletteCTError, match="cannot read"):
        M.grade_file(str(path))


def test_grade_file_rejects_an_oversized_file(tmp_path):
    path = tmp_path / "big.json"
    path.write_text(json.dumps(["#1f6feb"]), encoding="utf-8")
    path.write_bytes(b" " * (M.MAX_FILE_BYTES + 1))
    with pytest.raises(M.PaletteCTError, match="exceeds"):
        M.grade_file(str(path))


# ------------------------------------------------------------------ payloads
def test_json_payload_carries_the_schema_and_both_axes():
    rep = grade("#E69F00", "#56B4E9")
    payload = json.loads(M.to_json(rep))
    assert payload["schema"] == M.SCHEMA
    assert payload["tool"] == M.TOOL_NAME
    assert payload["thresholds"]["hard"] == pytest.approx(1.10)
    assert payload["thresholds"]["soft"] == pytest.approx(1.25)
    assert payload["thresholds"]["coef"] == [0.2126, 0.7152, 0.0722]
    pair = payload["pairs"][0]
    assert pair["ratio_srgb"] == pytest.approx(1.006999, abs=1e-6)
    assert pair["ratio_linear"] == pytest.approx(1.024506, abs=1e-6)
    assert pair["worst_axis"] == "srgb" and pair["inverted"] is True
    assert payload["rank_srgb"] == ["series_01", "series_02"]
    assert payload["rank_linear"] == ["series_02", "series_01"]


def test_json_counts_match_the_findings():
    rep = grade(*OKABE_ITO)
    payload = json.loads(M.to_json(rep))
    assert payload["counts"] == {
        "PC01_grey_collision": 2, "PC02_rank_inversion": 1,
        "PC03_grey_weak": 5}
    assert payload["errors"] == len(rep.errors) == 2
    assert payload["warnings"] == len(rep.warnings) == 6
    assert payload["advisories"] == 0
    assert sum(payload["counts"].values()) == len(payload["findings"])


def test_json_records_the_strict_flag():
    rep = grade("#0000ff", "#333300")
    assert json.loads(M.to_json(rep, strict=True))["strict"] is True
    assert json.loads(M.to_json(rep))["strict"] is False


def test_json_key_order_is_canonical_so_payloads_diff_bytewise():
    # Byte-determinism is a promise of the module: a consumer may diff two
    # payloads as text, so key order must not depend on build order.
    payload = json.loads(M.to_json(grade(*OKABE_ITO)))
    assert list(payload) == sorted(payload)
    assert list(payload["thresholds"]) == sorted(payload["thresholds"])
    assert list(payload["pairs"][0]) == sorted(payload["pairs"][0])
    assert list(payload["findings"][0]) == sorted(payload["findings"][0])


def test_reports_are_byte_deterministic():
    first = grade(*OKABE_ITO)
    second = grade(*OKABE_ITO)
    assert M.to_json(first) == M.to_json(second)
    assert M.format_report(first) == M.format_report(second)


def test_quiet_report_omits_the_series_and_pair_tables():
    rep = grade("#E69F00", "#56B4E9")
    full = M.format_report(rep)
    quiet = M.format_report(rep, quiet=True)
    assert "rank sRGB" in full and "ratio srgb" in full
    assert "rank sRGB" not in quiet and "ratio srgb" not in quiet
    assert quiet.endswith("TOTAL 1 error(s) 1 warning(s) 0 advisory(ies)")
    assert "PC01_grey_collision" in quiet


def test_finding_detail_names_both_transforms_and_the_floor():
    rep = grade("#E69F00", "#56B4E9")
    detail = rep.errors[0].detail
    assert "grayscale(1)" in detail and "print grey" in detail
    assert "1.007" in detail and "1.025" in detail and "1.1" in detail
    assert "SC 1.4.1" in detail


# ---------------------------------------------------------------------- CLI
def test_cli_clean_palette_is_rc0():
    proc = run("--palette", ",".join(VIRIDIS4))
    assert proc.returncode == 0
    assert "TOTAL 0 error(s) 0 warning(s) 0 advisory(ies)" in proc.stdout


def test_cli_collision_is_rc1():
    proc = run("--palette", "#E69F00,#56B4E9")
    assert proc.returncode == 1
    assert "PC01_grey_collision" in proc.stdout


def test_cli_warnings_alone_are_rc0_unless_strict():
    args = ("--palette", "#0000ff,#333300")
    proc = run(*args)
    assert proc.returncode == 0
    assert "PC02_rank_inversion" in proc.stdout
    assert run(*args, "--strict").returncode == 1


def test_cli_advisory_alone_is_rc0():
    proc = run("--palette", "#1f6feb")
    assert proc.returncode == 0
    assert "PC04_single_series" in proc.stdout


@pytest.mark.parametrize("args", [
    (),                                            # no input
    ("--palette", "nope"),                         # bad colour
    ("--palette", ""),                             # empty list
    ("--palette", "#1f6feb,#1f6feb"),              # duplicate
    ("--palette", "#1f6feb", "--file", "p.json"),  # mutually exclusive
    ("--palette", "#1f6feb", "--hard", "0.5"),     # floor below 1
    ("--palette", "#1f6feb", "--hard", "1.3",
     "--soft", "1.2"),                             # soft below hard
    ("--file", "absent.json"),                     # missing file
])
def test_cli_input_faults_are_rc2(args):
    proc = run(*args)
    assert proc.returncode == 2
    assert proc.stdout == ""
    assert "error:" in proc.stderr


def test_cli_json_flag_emits_the_schema():
    proc = run("--palette", "#E69F00,#56B4E9", "--json")
    assert proc.returncode == 1
    payload = json.loads(proc.stdout)
    assert payload["schema"] == M.SCHEMA
    assert payload["errors"] == 1


def test_cli_quiet_flag_drops_the_pair_table():
    proc = run("--palette", "#E69F00,#56B4E9", "--quiet")
    assert proc.returncode == 1
    assert "rank sRGB" not in proc.stdout
    assert "PC01_grey_collision" in proc.stdout


def test_cli_file_flag_reads_a_palette_document(tmp_path):
    path = tmp_path / "palette.json"
    path.write_text(json.dumps({"leader": "#E69F00",
                                "challenger": "#56B4E9"}), encoding="utf-8")
    proc = run("--file", str(path))
    assert proc.returncode == 1
    assert "leader/challenger" in proc.stdout


def test_cli_floor_flags_change_the_verdict():
    args = ("--palette", "#E69F00,#CC79A7")
    assert run(*args).returncode == 0
    assert run(*args, "--hard", "1.2", "--soft", "1.3").returncode == 1


# ------------------------------------------------------------------ surface
def test_module_is_importable_without_side_effects():
    assert M.SCHEMA == "l3-portfolio/mm2-palette-ct/v1"
    assert M.TOOL_NAME == "mm2_palette_ct_ok"
    assert set(M.ERROR_LAWS).isdisjoint(M.WARNING_LAWS)
    assert set(M.WARNING_LAWS).isdisjoint(M.ADVISORY_LAWS)
    assert set(M.ALL_LAWS) == (set(M.ERROR_LAWS) | set(M.WARNING_LAWS)
                               | set(M.ADVISORY_LAWS))
    assert M.DEFAULT_HARD < M.DEFAULT_SOFT
    assert set(M.__all__) <= set(dir(M))
