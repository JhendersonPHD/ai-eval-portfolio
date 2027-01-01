import pytest

from eval_confusion_stats import (binary_stats, build_matrix, per_class,
                                  summarize, summarize_predictions,
                                  validate_matrix)

BINARY = [[50, 5], [10, 35]]  # tn, fp, fn, tp
MULTI = [[8, 1, 1], [2, 6, 0], [0, 1, 7]]


def test_binary_stats_known_values():
    stats = binary_stats(BINARY)
    assert (stats["tn"], stats["fp"], stats["fn"], stats["tp"]) == (50, 5, 10, 35)
    assert stats["accuracy"] == pytest.approx(0.85)
    assert stats["specificity"] == pytest.approx(50 / 55)
    assert stats["precision"] == pytest.approx(35 / 40)
    assert stats["recall"] == pytest.approx(35 / 45)
    assert stats["f1"] == pytest.approx(2 * 0.875 * (35 / 45) / (0.875 + 35 / 45))


def test_per_class_multiclass():
    entries = per_class(MULTI)
    assert entries[0]["support"] == 10
    assert (entries[0]["tp"], entries[0]["fp"], entries[0]["fn"]) == (8, 2, 2)
    assert entries[0]["precision"] == pytest.approx(0.8)
    assert entries[0]["recall"] == pytest.approx(0.8)
    assert entries[1]["precision"] == pytest.approx(6 / 8)
    assert entries[1]["recall"] == pytest.approx(6 / 8)
    assert entries[2]["precision"] == pytest.approx(7 / 8)
    assert entries[2]["recall"] == pytest.approx(7 / 8)


def test_summarize_macro_micro_weighted():
    report = summarize(MULTI)
    assert report["total"] == 26
    assert report["accuracy"] == pytest.approx(21 / 26)
    # Multiclass micro P/R/F1 all equal accuracy.
    assert report["micro"]["precision"] == pytest.approx(21 / 26)
    assert report["micro"]["f1"] == pytest.approx(21 / 26)
    expected_macro_f1 = sum(e["f1"] for e in report["per_class"]) / 3
    assert report["macro"]["f1"] == pytest.approx(expected_macro_f1)
    # Weighted F1 is support-weighted, not the plain mean.
    assert report["weighted"]["f1"] == pytest.approx(
        sum(e["f1"] * e["support"] for e in report["per_class"]) / 26)
    assert "binary" not in report


def test_summarize_binary_includes_binary_block():
    report = summarize(BINARY)
    assert report["binary"]["f1"] == pytest.approx(binary_stats(BINARY)["f1"])
    assert report["macro"]["recall"] == pytest.approx(
        (50 / 55 + 35 / 45) / 2)


def test_zero_division_yields_zero():
    entry = per_class([[0, 0], [0, 5]])[0]
    assert entry["precision"] == 0.0 and entry["recall"] == 0.0
    assert entry["f1"] == 0.0


def test_validation_rejects_bad_shapes():
    for bad in ([], [[1, 2]], [[1, 2], [3]], [[1, -1], [0, 1]],
                [[1, 1.5], [0, 1]], [[True, 0], [0, 1]], "nope"):
        with pytest.raises(ValueError):
            validate_matrix(bad)
    with pytest.raises(ValueError):
        binary_stats([[1, 0, 0], [0, 1, 0], [0, 0, 1]])


def test_build_matrix_from_predictions():
    y_true = ["cat", "dog", "cat", "dog", "dog"]
    y_pred = ["cat", "cat", "cat", "dog", "dog"]
    matrix, labels = build_matrix(y_true, y_pred)
    assert labels == ["cat", "dog"]
    assert matrix == [[2, 0], [1, 2]]
    report = summarize_predictions(y_true, y_pred)
    assert report["matrix"] == matrix
    assert report["accuracy"] == pytest.approx(0.8)


def test_build_matrix_errors():
    with pytest.raises(ValueError):
        build_matrix([1], [1, 2])
    with pytest.raises(ValueError):
        build_matrix([], [])
    with pytest.raises(ValueError):
        build_matrix([1, 2], [1, 2], labels=[1])
