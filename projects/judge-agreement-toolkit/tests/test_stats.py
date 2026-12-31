"""Pinned statistics: hand-computed values, documented conventions, validation."""
import pytest

from judge_agreement import stats


# --- Cohen's kappa ---------------------------------------------------------

def test_cohen_kappa_perfect_agreement():
    assert stats.cohen_kappa(["a", "b", "a"], ["a", "b", "a"]) == pytest.approx(1.0)


def test_cohen_kappa_total_disagreement():
    # po = 0, pe = 0.5 -> kappa = -1
    assert stats.cohen_kappa(["a", "b"], ["b", "a"]) == pytest.approx(-1.0)


def test_cohen_kappa_hand_computed():
    # a = xxxxxxyy, b = xxxxxyyy -> po = 7/8
    # pe = (6/8)(5/8) + (2/8)(3/8) = 36/64 = 9/16
    # kappa = (7/8 - 9/16) / (1 - 9/16) = (5/16) / (7/16) = 5/7
    a = ["x"] * 6 + ["y"] * 2
    b = ["x"] * 5 + ["y"] * 3
    assert stats.cohen_kappa(a, b) == pytest.approx(5 / 7)


def test_cohen_kappa_degenerate_constant_raters():
    # documented convention: pe == 1 -> 1.0 when po == 1, else 0.0
    assert stats.cohen_kappa(["a", "a"], ["a", "a"]) == 1.0
    assert stats.cohen_kappa(["a", "a"], ["b", "b"]) == 0.0


def test_cohen_kappa_validation():
    with pytest.raises(ValueError):
        stats.cohen_kappa(["a"], ["a", "b"])
    with pytest.raises(ValueError):
        stats.cohen_kappa([], [])


def test_observed_and_expected_agreement():
    a = ["x", "x", "y"]
    b = ["x", "y", "y"]
    assert stats.observed_agreement(a, b) == pytest.approx(2 / 3)
    # pe = (2/3)(1/3) + (1/3)(2/3) = 4/9
    assert stats.expected_agreement(a, b) == pytest.approx(4 / 9)


def test_mean_pairwise_kappa_two_raters_equals_pairwise():
    rows = [["x", "x"], ["x", "y"], ["y", "y"], ["x", "y"]]
    assert stats.mean_pairwise_kappa(rows) == pytest.approx(
        stats.cohen_kappa(["x", "x", "y", "x"], ["x", "y", "y", "y"])
    )


def test_mean_pairwise_kappa_three_raters_hand_computed():
    # j0 == j2 (kappa 1); j0 vs j1 and j1 vs j2 both po=1/2, pe=1/2 -> 0
    # mean = (1 + 0 + 0) / 3 = 1/3
    rows = [["a", "a", "a"], ["b", "b", "b"], ["a", "b", "a"], ["b", "a", "b"]]
    assert stats.mean_pairwise_kappa(rows) == pytest.approx(1 / 3)


def test_mean_pairwise_kappa_validation():
    with pytest.raises(ValueError):
        stats.mean_pairwise_kappa([])
    with pytest.raises(ValueError):
        stats.mean_pairwise_kappa([["a"], ["b"]])
    with pytest.raises(ValueError):
        stats.mean_pairwise_kappa([["a", "b"], ["c"]])


# --- Krippendorff's alpha ---------------------------------------------------

def test_alpha_perfect_agreement():
    assert stats.krippendorff_alpha([[1, 1], [2, 2], [3, 3]]) == pytest.approx(1.0)


def test_alpha_single_category():
    assert stats.krippendorff_alpha([[7, 7], [7, 7]]) == pytest.approx(1.0)


def test_alpha_hand_computed():
    # units (1,1) (2,2) (3,3) (1,2): each ordered within-unit position
    # pair contributes weight 1/(m_u - 1) = 1, so
    #   o_11=2, o_22=2, o_33=2, o_12=1, o_21=1; n=8
    #   n_1=3, n_2=3, n_3=2
    #   Do_raw = o_12 + o_21 = 2
    #   De_raw = n^2 - sum(n_c^2) = 64 - (9+9+4) = 42
    #   alpha = 1 - (n-1)*Do_raw/De_raw = 1 - 7*2/42 = 2/3
    assert stats.krippendorff_alpha(
        [[1, 1], [2, 2], [3, 3], [1, 2]]
    ) == pytest.approx(2 / 3)


def test_alpha_missing_data_hand_computed():
    # unit1 [1,1,None] -> o_11 += 2 ; unit2 [2,None,2] -> o_22 += 2
    # unit3 [1,2,1]: m=3, w=1/2; ordered pairs give o_11 += 1, o_12 += 1, o_21 += 1
    # n=7; n_1=4, n_2=3; Do_raw=2; De_raw=4*3+3*4=24; alpha = 1 - 6*2/24 = 1/2
    assert stats.krippendorff_alpha(
        [[1, 1, None], [2, None, 2], [1, 2, 1]]
    ) == pytest.approx(1 / 2)


def test_alpha_interval_metric():
    assert stats.krippendorff_alpha(
        [[1.0, 1.0], [2.0, 2.0], [3.0, 3.0]], metric="interval"
    ) == pytest.approx(1.0)
    mixed = stats.krippendorff_alpha([[1.0, 3.0], [2.0, 2.0]], metric="interval")
    assert -1.0 <= mixed <= 1.0


def test_alpha_interval_rejects_strings():
    with pytest.raises(ValueError):
        stats.krippendorff_alpha([["a", "b"]], metric="interval")


def test_alpha_validation():
    with pytest.raises(ValueError):
        stats.krippendorff_alpha([[1, None]])       # fewer than 2 values
    with pytest.raises(ValueError):
        stats.krippendorff_alpha([])                # empty matrix
    with pytest.raises(ValueError):
        stats.krippendorff_alpha([[1, 2]], metric="ordinal")


# --- bootstrap CI -----------------------------------------------------------

def test_bootstrap_ci_deterministic_and_enclosing():
    rows = [[("a" if i % 2 else "b"), ("a" if (i + 1) % 3 else "b")] for i in range(40)]

    def stat(rs):
        return stats.cohen_kappa([r[0] for r in rs], [r[1] for r in rs])

    p1, lo1, hi1 = stats.bootstrap_ci(rows, stat, n_resamples=300, seed=7)
    p2, lo2, hi2 = stats.bootstrap_ci(rows, stat, n_resamples=300, seed=7)
    assert (p1, lo1, hi1) == (p2, lo2, hi2)
    assert lo1 <= p1 <= hi1
    assert lo1 <= hi1


def test_bootstrap_ci_alpha_point_matches_full_sample():
    matrix = [[1, 1], [2, 2], [1, 2], [2, 1], [1, 1], [2, 2]]
    point, lo, hi = stats.bootstrap_ci(
        matrix, stats.krippendorff_alpha, n_resamples=200, seed=3
    )
    assert point == pytest.approx(stats.krippendorff_alpha(matrix))
    assert lo <= point <= hi


def test_bootstrap_ci_validation():
    with pytest.raises(ValueError):
        stats.bootstrap_ci([], lambda r: 0.0)
    with pytest.raises(ValueError):
        stats.bootstrap_ci([[1]], lambda r: 0.0, n_resamples=0)
    with pytest.raises(ValueError):
        stats.bootstrap_ci([[1]], lambda r: 0.0, confidence=1.5)


# --- interpretation + confusion ---------------------------------------------

def test_interpret_kappa_bands():
    assert stats.interpret_kappa(-0.1) == "less than chance"
    assert stats.interpret_kappa(0.1) == "slight"
    assert stats.interpret_kappa(0.3) == "fair"
    assert stats.interpret_kappa(0.5) == "moderate"
    assert stats.interpret_kappa(0.7) == "substantial"
    assert stats.interpret_kappa(0.9) == "almost perfect"


def test_confusion_counts():
    counts = stats.confusion_counts([["a", "a"], ["a", "b"], ["b", "a"], ["a", "a"]])
    assert counts[("a", "a")] == 2
    assert counts[("a", "b")] == 1
    assert counts[("b", "a")] == 1
    with pytest.raises(ValueError):
        stats.confusion_counts([["a", "b", "c"]])
