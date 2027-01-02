import pytest

from ft7_unit_nm_q13 import (
    UnitNmError,
    format_latency,
    format_memory,
    format_percent,
    normalize_metric,
    parse_latency,
    parse_memory,
    parse_percent,
    render_markdown,
)


def test_latency_scaling_and_roundtrip():
    assert format_latency(250) == "250 ms"
    assert format_latency(1500) == "1.5 s"
    assert parse_latency("1.5 s") == 1500.0
    assert parse_latency("250 ms") == 250.0
    assert normalize_metric(2000, "latency") == "2 s"


def test_memory_scaling_and_roundtrip():
    assert format_memory(512 * 1024 ** 2) == "512 MiB"
    assert format_memory(1536 * 1024 ** 2) == "1.5 GiB"
    assert format_memory(512) == "512 B"
    assert parse_memory("1.5 GiB") == int(1.5 * 1024 ** 3)
    assert parse_memory("512 mib") == 512 * 1024 ** 2


def test_percent_fraction_and_value():
    assert format_percent(0.87) == "87%"
    assert format_percent(87, percent_value=True) == "87%"
    assert parse_percent("87%") == pytest.approx(0.87)
    with pytest.raises(UnitNmError):
        format_percent(1.5)
    with pytest.raises(UnitNmError):
        normalize_metric(1, "tokens")


def test_render_markdown():
    md = render_markdown([{"label": "p95", "value": 1500, "kind": "latency"}])
    assert "| p95 | 1500 | latency | `1.5 s` |" in md
