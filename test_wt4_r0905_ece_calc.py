import pytest

from wt4_r0905_ece_calc import bin_index, calibration_bins, compute_ece


def test_bin_index_edges():
    assert bin_index(0.0) == 0
    assert bin_index(0.999) == 9
    assert bin_index(1.0) == 9  # last bin, not out of range
    assert bin_index(0.5, num_bins=2) == 1
    with pytest.raises(ValueError):
        bin_index(1.01)


def test_perfect_calibration():
    # Confidence 0.5 with 50% success in the same bin -> gap 0.
    report = compute_ece([(0.5, True), (0.5, False)])
    assert report["ece"] == 0.0 and report["mce"] == 0.0
    assert report["checked"] == 2 and len(report["bins"]) == 1


def test_ece_weighting():
    # Bin 9: two records conf 0.95, both correct -> gap 0.05, weight 2/3.
    # Bin 0: one record conf 0.05, wrong -> gap 0.05, weight 1/3.
    report = compute_ece([(0.95, True), (0.95, True), (0.05, False)])
    assert report["ece"] == pytest.approx(0.05)
    assert report["mce"] == pytest.approx(0.05)
    assert [b["count"] for b in report["bins"]] == [1, 2]  # sorted by edge
    # Overconfident bin: conf 0.9, all wrong -> gap 0.9.
    assert compute_ece([(0.9, False)])["ece"] == pytest.approx(0.9)


def test_dict_records_and_empty():
    report = compute_ece([{"confidence": 0.5, "correct": True}])
    assert report["checked"] == 1 and report["ece"] == pytest.approx(0.5)
    assert compute_ece([]) == {"schema": "l3-portfolio/wt4-r0905-ece-calc/v1",
                               "num_bins": 10, "checked": 0, "ece": 0.0,
                               "mce": 0.0, "bins": []}
    with pytest.raises(ValueError):
        calibration_bins([(0.5, 1)])  # correct must be bool
