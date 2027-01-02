import pytest

from ft7_unit_label_ok import (
    UnitLabelError,
    build_unit_label_map,
    format_metric_label,
    render_markdown,
    unit_for_key,
)


def test_unit_derivation_and_labels():
    assert unit_for_key("latency_ms") == "ms"
    assert unit_for_key("tokens_per_second") == "tok/s"
    assert unit_for_key("accuracy_pct") == "%"
    assert unit_for_key("cost_usd") == "$"
    assert unit_for_key("mystery_metric", default="count") == "count"
    with pytest.raises(UnitLabelError):
        unit_for_key("mystery_metric")
    entry = format_metric_label("llm_latency_p95_ms")
    assert entry == {"key": "llm_latency_p95_ms", "label": "LLM Latency P95",
                     "unit": "ms", "ok": True}
    assert format_metric_label("accuracy_pct")["label"] == "Accuracy"
    assert format_metric_label("unknown_thing")["ok"] is False


def test_map_and_render():
    result = build_unit_label_map(["latency_ms", "tokens_per_sec", "accuracy_pct"])
    assert result["ok"] is True and result["total"] == 3
    assert result["units"]["tokens_per_sec"]["unit"] == "tok/s"
    assert "| `latency_ms` | Latency | ms | True |" in render_markdown(result)
    with pytest.raises(UnitLabelError):
        build_unit_label_map(["latency_ms", "latency_ms"])
    assert unit_for_key("custom_key", overrides={"custom_key": "widgets"}) == "widgets"
