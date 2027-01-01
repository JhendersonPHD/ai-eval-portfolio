import pytest

from benchmark_table_sort import (
    BenchmarkTableError,
    build_delta_table,
    rank_scores,
    relative_improvement,
    render_html,
    render_markdown,
)


def _runs():
    return [
        {"run_id": "v1", "scores": {"accuracy": 0.80, "latency_ms": 200.0,
                                     "recall": 0.60, "legacy": 0.50}},
        {"run_id": "v2", "scores": {"accuracy": 0.84, "latency_ms": 180.0,
                                     "recall": 0.60, "newbench": 0.90}},
    ]


def test_relative_improvement_direction_aware():
    assert relative_improvement(0.80, 0.84) == pytest.approx(0.05)
    assert relative_improvement(200.0, 180.0, higher_is_better=False) == pytest.approx(0.10)
    assert relative_improvement(0.0, 5.0) is None
    assert relative_improvement(0.5, 0.5) == 0.0


def test_rank_scores_competition_ties():
    assert rank_scores({"a": 0.9, "b": 0.8, "c": 0.8, "d": 0.7}) == {
        "a": 1, "b": 2, "c": 2, "d": 4}
    assert rank_scores({"a": 100.0, "b": 50.0}, higher_is_better=False) == {
        "a": 2, "b": 1}


def test_build_delta_table_default_first_vs_last():
    report = build_delta_table(_runs(), higher_is_better={"latency_ms": False})
    assert report["baseline_run_id"] == "v1"
    assert report["current_run_id"] == "v2"
    by_name = {r["benchmark"]: r for r in report["rows"]}
    acc = by_name["accuracy"]
    assert acc["status"] == "improved"
    assert acc["absolute_delta"] == pytest.approx(0.04)
    assert acc["relative_pct"] == pytest.approx(5.0)
    assert by_name["latency_ms"]["status"] == "improved"
    assert by_name["latency_ms"]["relative_pct"] == pytest.approx(10.0)
    assert by_name["recall"]["status"] == "unchanged"
    assert by_name["newbench"]["status"] == "new"
    assert by_name["newbench"]["rank_delta"] is None
    assert by_name["legacy"]["status"] == "dropped"
    assert report["counts"] == {"improved": 2, "unchanged": 1, "new": 1, "dropped": 1}


def test_rank_delta_positive_means_moved_up():
    runs = [
        {"run_id": "v1", "scores": {"a": 0.5, "b": 0.9}},
        {"run_id": "v2", "scores": {"a": 0.95, "b": 0.9}},
    ]
    report = build_delta_table(runs)
    by_name = {r["benchmark"]: r for r in report["rows"]}
    assert by_name["a"]["baseline_rank"] == 2
    assert by_name["a"]["current_rank"] == 1
    assert by_name["a"]["rank_delta"] == 1
    assert report["rows"][0]["benchmark"] == "a"  # default sort: rank_delta first


def test_explicit_run_ids_and_sort_benchmark():
    runs = _runs() + [{"run_id": "v3", "scores": {"accuracy": 0.99}}]
    report = build_delta_table(runs, baseline_run_id="v1", current_run_id="v3",
                               sort="benchmark")
    assert report["current_run_id"] == "v3"
    assert [r["benchmark"] for r in report["rows"]] == sorted(
        r["benchmark"] for r in report["rows"])
    with pytest.raises(BenchmarkTableError):
        build_delta_table(runs, baseline_run_id="v1", current_run_id="v1")
    with pytest.raises(BenchmarkTableError):
        build_delta_table(runs, current_run_id="missing")


def test_validation():
    with pytest.raises(BenchmarkTableError):
        build_delta_table([])
    with pytest.raises(BenchmarkTableError):
        build_delta_table([{"run_id": "v1", "scores": {"a": 1.0}},
                           {"run_id": "v1", "scores": {"a": 2.0}}])
    with pytest.raises(BenchmarkTableError):
        build_delta_table([{"run_id": "v1", "scores": {"a": True}},
                           {"run_id": "v2", "scores": {"a": 2.0}}])
    with pytest.raises(BenchmarkTableError):
        build_delta_table([{"run_id": "v1", "scores": {"GlassThorn": 1.0}},
                           {"run_id": "v2", "scores": {"GlassThorn": 2.0}}])
    with pytest.raises(BenchmarkTableError):
        build_delta_table(_runs(), sort="bogus")


def test_render_markdown_and_html_escape():
    report = build_delta_table(_runs(), higher_is_better={"latency_ms": False})
    md = render_markdown(report)
    assert "Benchmark delta: v1 → v2" in md
    assert "| accuracy | improved |" in md
    assert "| newbench | new |" in md
    html_out = render_html(report)
    assert "<caption>Benchmark delta: v1 → v2</caption>" in html_out
    assert "<td>accuracy</td>" in html_out
