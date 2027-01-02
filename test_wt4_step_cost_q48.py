import pytest

from wt4_step_cost_q48 import aggregate_steps, aggregate_traces, normalize_step


def test_aggregate_known_sums_and_aliases():
    result = aggregate_steps([
        {"action": "click", "prompt_tokens": 100, "completion_tokens": 20,
         "latency_ms": 250, "retries": 1, "cost_usd": 0.01},
        {"action": "click", "input_tokens": 50, "output_tokens": 10,
         "duration_ms": 100, "retry_count": 0},
        {"action": "type", "prompt_tokens": 30, "latency_ms": 50},
    ])
    assert result["steps"] == 3
    assert result["prompt_tokens"] == 180
    assert result["completion_tokens"] == 30
    assert result["total_tokens"] == 210
    assert result["latency_ms"] == 400
    assert result["retries"] == 1
    assert result["cost_usd"] == 0.01
    assert result["by_action"]["click"]["steps"] == 2
    assert result["by_action"]["click"]["total_tokens"] == 180
    assert result["by_action"]["type"]["total_tokens"] == 30


def test_pricing_from_tokens_and_explicit_cost_wins():
    priced = normalize_step({"prompt_tokens": 1000, "completion_tokens": 2000},
                            price_per_1k={"input": 1.0, "output": 3.0})
    assert priced["cost_usd"] == pytest.approx(7.0)  # 1*1 + 2*3
    explicit = normalize_step({"prompt_tokens": 1000, "cost_usd": 0.5},
                              price_per_1k={"input": 1.0})
    assert explicit["cost_usd"] == 0.5
    assert normalize_step({})["action"] == "unknown"


def test_validation_and_empty():
    assert aggregate_steps([])["total_tokens"] == 0.0
    assert aggregate_steps([])["by_action"] == {}
    with pytest.raises(ValueError):
        aggregate_steps([{"prompt_tokens": -1}])
    with pytest.raises(ValueError):
        aggregate_steps([{"retries": 1.5}])
    with pytest.raises(ValueError):
        aggregate_steps([{"latency_ms": "fast"}])
    with pytest.raises(ValueError):
        aggregate_steps(["click"])


def test_batch_report():
    entries, report = aggregate_traces([
        {"id": "t1", "steps": [{"action": "click", "prompt_tokens": 10,
                                "latency_ms": 100, "retries": 2}]},
        [{"action": "scroll", "completion_tokens": 5, "latency_ms": 50}],
    ])
    assert report["traces"] == 2 and report["total_steps"] == 2
    assert report["total_tokens"] == 15
    assert report["total_latency_ms"] == 150
    assert report["total_retries"] == 2
    assert entries[0]["id"] == "t1" and entries[1]["id"] is None
    assert aggregate_traces([])[1]["total_cost_usd"] == 0.0
