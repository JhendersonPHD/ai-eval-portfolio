import pytest

from latency_percentile_tbl import (
    LatencyError,
    best_by,
    build_percentile_table,
    percentile,
    render_percentile_table_html,
    render_percentile_table_markdown,
)


def test_percentile_linear_interpolation():
    values = list(range(10, 101, 10))  # 10..100, n=10
    assert percentile(values, 50) == pytest.approx(55.0)
    assert percentile(values, 90) == pytest.approx(91.0)
    assert percentile(values, 95) == pytest.approx(95.5)
    assert percentile(values, 99) == pytest.approx(99.1)
    assert percentile(values, 0) == 10.0
    assert percentile(values, 100) == 100.0
    assert percentile([42], 95) == 42.0
    with pytest.raises(LatencyError):
        percentile(values, 101)
    with pytest.raises(LatencyError):
        percentile([], 50)


def test_build_table_with_tail_ratios():
    rows = build_percentile_table(
        {"baseline": list(range(10, 101, 10)), "constant": [100] * 5}
    )
    baseline, constant = rows
    assert baseline["n"] == 10 and baseline["mean"] == 55.0
    assert baseline["p50"] == 55.0 and baseline["p95"] == 95.5
    assert baseline["p99"] == 99.1
    assert baseline["p95_p50"] == pytest.approx(1.736)
    assert baseline["p99_p50"] == pytest.approx(1.802)
    assert best_by(rows, percentile="p95") == "baseline"  # 95.5 < 100
    assert constant["p99_p50"] == 1.0


def test_list_input_aliases_and_validation():
    rows = build_percentile_table(
        [{"name": "svc-a", "latencies": [10, 20, 30, 40]}]
    )
    assert rows[0]["p50"] == 25.0 and rows[0]["p90"] == 37.0
    with pytest.raises(LatencyError):
        build_percentile_table([{"name": "x", "values": [1]}, {"name": "x", "values": [2]}])
    with pytest.raises(LatencyError):
        build_percentile_table({"svc": [10, -1]})
    with pytest.raises(LatencyError):
        build_percentile_table([{"name": "x", "values": [1]}, {"name": "x", "values": [2]}])
    with pytest.raises(LatencyError):
        build_percentile_table({"GlassThorn svc": [1]})


def test_render_markdown_and_html():
    rows = build_percentile_table({"baseline": list(range(10, 101, 10))})
    markdown = render_percentile_table_markdown(rows)
    assert "| Name | n | mean | p50 | p90 | p95 | p99 | p90/p50 | p95/p50 | p99/p50 | p99/p95 |" in markdown
    assert "| baseline | 10 | 55.00 | 55.00 | 91.00 | 95.50 | 99.10 | 1.655 | 1.736 | 1.802 | 1.038 |" in markdown
    html_out = render_percentile_table_html(rows)
    assert "<caption>Latency percentiles (ms)</caption>" in html_out
    assert '<th scope="row">baseline</th>' in html_out
    assert '<th scope="col">p95/p50</th>' in html_out
