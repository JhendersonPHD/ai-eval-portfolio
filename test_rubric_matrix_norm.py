import pytest

from rubric_matrix_norm import (
    RubricError,
    normalize_criteria,
    normalize_matrix,
    render_matrix_markdown,
    scale_value,
    summarize_normalized,
)

CRITERIA = [
    {"id": "accuracy", "min": 0, "max": 100, "higher_is_better": True, "weight": 2.0},
    {"id": "latency", "min": 0, "max": 1000, "higher_is_better": False},
    {"id": "clarity", "min": 1, "max": 5, "higher_is_better": True},
]


def test_scale_higher_and_lower_is_better():
    accuracy, latency, clarity = normalize_criteria(CRITERIA)
    assert scale_value(50, accuracy) == 50.0
    assert scale_value(0, latency) == 100.0
    assert scale_value(1000, latency) == 0.0
    assert scale_value(3, clarity) == 50.0
    assert scale_value(None, accuracy) is None
    with pytest.raises(RubricError):
        scale_value(101, accuracy)
    with pytest.raises(RubricError):
        scale_value(0, clarity)


def test_normalize_matrix_skip_missing_and_weighted():
    rows = normalize_matrix(
        [
            {"subject": "model-a", "scores": {"accuracy": 80, "latency": 200, "clarity": 4}},
            {"subject": "model-b", "scores": {"accuracy": 60, "latency": 500}},
        ],
        CRITERIA,
    )
    # model-a: accuracy 80 (w2), latency 80, clarity 75 -> (160+80+75)/4 = 78.75
    assert rows[0]["weighted_score"] == 78.75
    assert rows[0]["coverage"] == 1.0
    # model-b: accuracy 60 (w2), latency 50 -> (120+50)/3 = 56.67, clarity skipped
    assert rows[1]["scores"]["clarity"] is None
    assert rows[1]["weighted_score"] == 56.67
    assert rows[1]["coverage"] == pytest.approx(2 / 3, abs=1e-3)


def test_missing_zero_and_error_policies():
    matrix = [{"subject": "model-b", "scores": {"accuracy": 60}}]
    zero = normalize_matrix(matrix, CRITERIA, missing="zero")
    assert zero[0]["scores"] == {"accuracy": 60.0, "latency": 0.0, "clarity": 0.0}
    assert zero[0]["coverage"] == 1.0
    with pytest.raises(RubricError, match="latency"):
        normalize_matrix(matrix, CRITERIA, missing="error")


def test_flat_rows_dict_input_and_validation():
    rows = normalize_matrix(
        {"model-a": {"accuracy": 100, "latency": 0, "clarity": 5}},
        CRITERIA,
    )
    assert rows[0]["weighted_score"] == 100.0
    flat = normalize_matrix(
        [{"subject": "model-a", "accuracy": 0, "latency": 1000, "clarity": 1}],
        CRITERIA,
    )
    assert flat[0]["weighted_score"] == 0.0
    with pytest.raises(RubricError):
        normalize_matrix([{"subject": "x", "scores": {"bogus": 1}}], CRITERIA)
    with pytest.raises(RubricError):
        normalize_matrix(
            [{"subject": "x", "scores": {}}, {"subject": "x", "scores": {}}], CRITERIA
        )
    with pytest.raises(RubricError):
        normalize_criteria([{"id": "bad", "min": 5, "max": 5}])


def test_summary_ranking_and_markdown():
    rows = normalize_matrix(
        [
            {"subject": "model-b", "scores": {"accuracy": 60, "latency": 500}},
            {"subject": "model-a", "scores": {"accuracy": 80, "latency": 200, "clarity": 4}},
        ],
        CRITERIA,
    )
    summary = summarize_normalized(rows)
    assert summary["ranking"] == ["model-a", "model-b"]
    assert summary["criteria"]["accuracy"] == {"mean": 70.0, "count": 2, "missing": 0}
    assert summary["criteria"]["clarity"] == {"mean": 75.0, "count": 1, "missing": 1}
    table = render_matrix_markdown(rows, CRITERIA)
    assert "| Subject | accuracy | latency | clarity | Weighted |" in table
    assert "| model-a | 80.0 | 80.0 | 75.0 | 78.8 |" in table
    assert "| model-b | 60.0 | 50.0 | — | 56.7 |" in table
