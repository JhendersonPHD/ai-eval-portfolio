import pytest

from eval_slice_compare import (
    SliceError,
    compare_slices,
    normalize_run,
    render_slice_comparison_markdown,
    summarize_comparison,
)

BASELINE = {
    "name": "model-a",
    "slices": {
        "math": {"passed": 80, "total": 100},
        "coding": {"passed": 45, "total": 50},
        "legacy": {"passed": 10, "total": 10},
    },
}
CANDIDATE = {
    "name": "model-b",
    "slices": [
        {"slice": "math", "passed": 90, "total": 100},
        {"slice": "coding", "passed": 45, "total": 50},
        {"slice": "new-slice", "passed": 3, "total": 5},
    ],
}

def test_compare_deltas_directions_and_warnings():
    records = compare_slices(BASELINE, CANDIDATE, min_samples=60)
    by_slice = {r["slice"]: r for r in records}
    assert by_slice["math"]["delta_pp"] == 10.0
    assert by_slice["math"]["direction"] == "up" and by_slice["math"]["warnings"] == []
    assert by_slice["coding"]["direction"] == "flat"
    assert by_slice["coding"]["delta_pp"] == 0.0
    assert by_slice["coding"]["warnings"] == ["small-sample"]
    assert by_slice["legacy"]["direction"] == "missing"
    assert by_slice["legacy"]["warnings"] == ["missing-in-candidate", "small-sample"]
    assert by_slice["new-slice"]["warnings"] == ["missing-in-baseline", "small-sample"]
    assert [r["slice"] for r in records] == ["coding", "legacy", "math", "new-slice"]


def test_summary_and_markdown():
    records = compare_slices(BASELINE, CANDIDATE)
    summary = summarize_comparison(records)
    assert summary == {
        "slices": 4, "improved": 1, "regressed": 0, "flat": 1, "missing": 2,
        "mean_delta_pp": 5.0, "best_slice": "math", "worst_slice": "coding",
    }
    markdown = render_slice_comparison_markdown(records)
    assert "| Slice | baseline | candidate | delta (pp) | warnings |" in markdown
    assert "| math | 80.0% (80/100) | 90.0% (90/100) | +10.00 | — |" in markdown
    assert "| legacy | 100.0% (10/10) | — | — | missing-in-candidate, small-sample |" in markdown


def test_validation_and_min_samples():
    assert normalize_run(BASELINE)["slices"]["math"]["pass_rate"] == 0.8
    with pytest.raises(SliceError):
        normalize_run({"name": "x", "slices": {"s": {"passed": 11, "total": 10}}})
    with pytest.raises(SliceError):
        normalize_run({"name": "x", "slices": {"s": {"passed": 1, "total": 0}}})
    records = compare_slices(BASELINE, CANDIDATE, min_samples=5)
    by_slice = {r["slice"]: r for r in records}
    assert by_slice["coding"]["warnings"] == []
    assert by_slice["new-slice"]["warnings"] == ["missing-in-baseline"]
    with pytest.raises(SliceError):
        compare_slices(BASELINE, CANDIDATE, min_samples=0)
