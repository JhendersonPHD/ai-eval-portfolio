import pytest

from chart_color_cvd_chk import (check_adjacent_palette, check_pair,
                                 perceptual_distance)

# Okabe-Ito palette: designed to stay distinguishable under CVD.
OKABE_ITO = ["#0072b2", "#e69f00", "#009e73", "#cc79a7"]


def test_identical_colors_zero_distance():
    assert perceptual_distance("#0072b2", "#0072b2") == pytest.approx(0.0)
    assert perceptual_distance("#0072b2", "#0072b2", "protan") == pytest.approx(0.0)


def test_distinct_colors_positive_distance():
    assert perceptual_distance("#0072b2", "#e69f00") > 10.0
    with pytest.raises(ValueError):
        perceptual_distance("#0072b2", "blue")


def test_red_green_collapse_under_protan():
    # Red vs green: far apart normally, much closer under protanopia.
    normal = perceptual_distance("#d55e00", "#009e73")
    protan = perceptual_distance("#d55e00", "#009e73", "protan")
    assert protan < normal


def test_check_pair_reports_all_deficiencies():
    pair = check_pair("#0072b2", "#e69f00")
    assert set(pair["by_deficiency"]) == {"protan", "deutan", "tritan"}
    assert pair["worst_delta_e"] == min(pair["by_deficiency"].values())
    assert pair["worst_deficiency"] in pair["by_deficiency"]
    assert pair["ok"] is (pair["worst_delta_e"] >= pair["min_delta_e"])


def test_okabe_ito_palette_passes():
    report = check_adjacent_palette(OKABE_ITO)
    assert report["checked_pairs"] == 3
    assert report["ok"] is True
    assert all(p["ok"] for p in report["pairs"])


def test_duplicate_adjacent_colors_fail():
    with pytest.raises(Exception):
        check_adjacent_palette(["#0072b2", "#0072b2", "#e69f00"])
    # Near-identical adjacent colors fail the dE floor.
    report = check_adjacent_palette(["#0072b2", "#0072b3", "#e69f00"])
    assert report["ok"] is False
    assert report["pairs"][0]["ok"] is False
    assert report["worst_pair"]["worst_delta_e"] < 1.0


def test_series_document_input():
    report = check_adjacent_palette({"series": [
        {"name": "A", "color": "#0072b2"},
        {"name": "B", "color": "#e69f00"}]})
    assert report["pairs"][0]["a"] == "A"
    assert report["pairs"][0]["b"] == "B"


def test_single_color_rejected_and_threshold_respected():
    with pytest.raises(ValueError):
        check_adjacent_palette(["#0072b2"])
    # A huge threshold makes even Okabe-Ito fail.
    assert check_adjacent_palette(OKABE_ITO, min_delta_e=1000.0)["ok"] is False
    # Severity 0 is normal vision for every deficiency.
    pair = check_pair("#0072b2", "#e69f00", severity=0)
    assert all(v == pytest.approx(pair["normal_delta_e"])
               for v in pair["by_deficiency"].values())
