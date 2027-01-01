import pytest

from eval_cost_breakdown import SCHEMA, UsageRecord, breakdown, price_record

PRICING = {
    "model-a": {"prompt": 3.0, "cached": 0.3, "output": 15.0, "reasoning": 15.0},
    "model-b": {"prompt": 1.0, "output": 2.0},  # defaults: cached=prompt, reasoning=output
}


def test_price_record_exact_math():
    r = UsageRecord("model-a", "cua", prompt_tokens=1_000_000,
                    cached_tokens=500_000, reasoning_tokens=200_000,
                    output_tokens=1_000_000)
    # prompt 3.0 + cached 0.15 + reasoning 3.0 + output 15.0
    assert price_record(r, PRICING) == {
        "prompt": 3.0, "cached": 0.15, "reasoning": 3.0, "output": 15.0,
        "total": 21.15}


def test_price_record_rate_defaults():
    r = UsageRecord("model-b", "code", prompt_tokens=1_000_000,
                    cached_tokens=1_000_000, reasoning_tokens=500_000,
                    output_tokens=1_000_000)
    assert price_record(r, PRICING) == {
        "prompt": 1.0, "cached": 1.0, "reasoning": 1.0, "output": 2.0,
        "total": 5.0}


def test_record_validation():
    with pytest.raises(ValueError):
        UsageRecord("m", "s", prompt_tokens=10, cached_tokens=11)
    with pytest.raises(ValueError):
        UsageRecord("m", "s", output_tokens=5, reasoning_tokens=6)
    with pytest.raises(ValueError):
        UsageRecord("m", "s", prompt_tokens=-1)
    with pytest.raises(ValueError):
        UsageRecord("m", "s", prompt_tokens=1.5)
    with pytest.raises(ValueError):
        UsageRecord("", "s")


def test_pricing_validation():
    r = UsageRecord("model-a", "s", prompt_tokens=1)
    with pytest.raises(KeyError):
        price_record(r, {})
    with pytest.raises(ValueError):
        price_record(r, {"model-a": {"prompt": 1.0}})  # missing output
    with pytest.raises(ValueError):
        price_record(r, {"model-a": {"prompt": -1.0, "output": 1.0}})


def test_breakdown_by_slice_and_model():
    records = [
        UsageRecord("model-a", "cua", prompt_tokens=1_000_000,
                    cached_tokens=500_000, output_tokens=1_000_000),
        UsageRecord("model-a", "code", prompt_tokens=1_000_000,
                    output_tokens=1_000_000),
        UsageRecord("model-b", "cua", prompt_tokens=1_000_000,
                    output_tokens=1_000_000),
    ]
    report = breakdown(records, PRICING)
    assert report["schema"] == SCHEMA
    assert list(report["by_slice"]) == ["code", "cua"]  # sorted
    assert report["by_slice"]["cua"]["records"] == 2
    assert report["by_slice"]["cua"]["tokens"]["cached"] == 500_000
    assert report["by_slice"]["cua"]["cache_hit_rate"] == 0.25
    assert report["by_slice"]["code"]["cost"]["total"] == 18.0
    assert report["by_model"]["model-a"]["records"] == 2
    assert report["totals"]["records"] == 3
    assert abs(sum(b["share"] for b in report["by_slice"].values()) - 1.0) < 1e-6


def test_breakdown_empty_and_zero_cost():
    report = breakdown([], PRICING)
    assert report["by_slice"] == {} and report["totals"]["cost"]["total"] == 0.0
    assert report["totals"]["cache_hit_rate"] == 0.0
    free = breakdown([UsageRecord("model-b", "s")],
                     {"model-b": {"prompt": 0.0, "output": 0.0}})
    assert free["by_slice"]["s"]["share"] == 0.0
