import pytest

from ft7_bench_facets import (
    BenchFacetsError,
    build_bench_facets,
    facet_values,
    filter_benchmarks,
    render_markdown,
)

_BENCHES = [
    {"id": "mmlu-like", "title": "MMLU-like Eval",
     "domain": "knowledge", "task_type": "multiple-choice",
     "metric_family": ["accuracy", "calibration"]},
    {"id": "latency-bench", "title": "Latency Bench",
     "domain": "systems", "task_type": "serving",
     "metric_family": "latency"},
    {"id": "unclassified-bench", "title": "Unclassified Bench"},
]


def test_build_and_filter():
    index = build_bench_facets(_BENCHES)
    assert index["facets"]["domain"]["knowledge"]["benchmark_ids"] == ["mmlu-like"]
    assert index["facets"]["metric_family"]["accuracy"]["count"] == 1
    assert index["facets"]["domain"]["unclassified"]["benchmark_ids"] == ["unclassified-bench"]
    assert index["totals"]["classified"]["domain"] == 2
    assert filter_benchmarks(index, domain="Knowledge") == ["mmlu-like"]
    assert filter_benchmarks(index, domain="knowledge", task_type="serving") == []
    assert filter_benchmarks(index, metric_family="calibration") == ["mmlu-like"]
    assert facet_values(index, "domain")[0][0] == "knowledge"
    assert "| `knowledge` | 1 | mmlu-like |" in render_markdown(index)


def test_validation_and_aliases():
    with pytest.raises(BenchFacetsError):
        build_bench_facets([])
    with pytest.raises(BenchFacetsError):
        filter_benchmarks(build_bench_facets(_BENCHES))
    alias = build_bench_facets([{"id": "x", "category": "Safety",
                                 "task": "judging", "family": "score"}])
    assert alias["facets"]["domain"]["safety"]["benchmark_ids"] == ["x"]
    assert alias["facets"]["task_type"]["judging"]["benchmark_ids"] == ["x"]
