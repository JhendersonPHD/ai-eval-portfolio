import pytest

from ft7_metric_unit_fmt import (
    MetricUnitError,
    clean_metric,
    clean_metric_units,
    format_metric,
    normalize_unit,
    parse_metric_string,
    render_markdown_table,
)


def test_canonical_formatting_per_unit():
    assert format_metric(347, "ms") == "347 ms"
    assert format_metric(347.26, "milliseconds") == "347.3 ms"
    assert format_metric(83.26, "%") == "83.3%"
    assert format_metric(83.26, "percent") == "83.3%"
    assert format_metric(2.5, "x") == "2.5x"
    assert format_metric(2.567, "speedup") == "2.57x"
    assert format_metric(999, "tokens") == "999 tokens"
    assert format_metric(1234, "tok") == "1,234 tokens"
    assert format_metric(1_200_000, "tokens") == "1.20M tokens"
    assert format_metric(3_400_000_000, "tokens") == "3.40B tokens"


def test_validation_and_aliases():
    assert normalize_unit("×") == "x" and normalize_unit("pct") == "%"
    with pytest.raises(MetricUnitError):
        format_metric(-1, "ms")
    with pytest.raises(MetricUnitError):
        format_metric(1.5, "tokens")
    with pytest.raises(MetricUnitError):
        format_metric(float("nan"), "%")
    with pytest.raises(MetricUnitError):
        format_metric(True, "%")
    with pytest.raises(MetricUnitError):
        format_metric(1, "seconds")


def test_parse_and_clean_strings():
    assert parse_metric_string("83.3%") == (83.3, "%")
    assert parse_metric_string("347 ms") == (347.0, "ms")
    assert parse_metric_string("2.5x") == (2.5, "x")
    assert parse_metric_string("1,234 tokens") == (1234.0, "tokens")
    assert parse_metric_string("1.2k tokens") == (1200.0, "tokens")
    assert parse_metric_string("1.2M tokens") == (1200000.0, "tokens")
    assert clean_metric("1.2M tokens") == "1.20M tokens"
    assert clean_metric(83.26, "percent") == "83.3%"
    assert clean_metric("347ms", "ms") == "347 ms"
    with pytest.raises(MetricUnitError):
        clean_metric("347ms", "%")
    with pytest.raises(MetricUnitError):
        parse_metric_string("42")
    with pytest.raises(MetricUnitError):
        clean_metric(42)


def test_batch_and_markdown_table():
    results = clean_metric_units([
        {"label": "Latency", "value": 347.26, "unit": "ms"},
        {"label": "Accuracy", "value": "83.3%"},
        {"label": "Speedup", "value": 2.5, "unit": "x"},
        {"label": "Tokens", "value": "1.2k tokens"},
        {"label": "Bad", "value": -1, "unit": "ms"},
        {"label": "NoValue"},
    ])
    assert [r["ok"] for r in results] == [True, True, True, True, False, False]
    assert results[0]["formatted"] == "347.3 ms"
    assert results[3]["formatted"] == "1,200 tokens"
    table = render_markdown_table(results)
    assert "| Latency | 347.3 ms |" in table and "| Bad | ERROR:" in table
    with pytest.raises(MetricUnitError):
        clean_metric_units({"label": "x"})
