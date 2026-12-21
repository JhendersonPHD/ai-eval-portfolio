"""Hand-computed anchors for the KV-cache, cost and scenario math.

Every number here was derived by hand before the code existed; the tests
pin the implementation to the documented formulas, not to itself.
"""
import math

import pytest

from inference_roi import (
    QUALITY_PENALTY,
    QUANT_LEVELS,
    ModelSpec,
    PriceSheet,
    Workload,
    concurrency_for_level,
    cost_per_effective_request_usd,
    cost_per_request_usd,
    default_model,
    default_prices,
    default_workload,
    evaluate_suite,
    hit_rate_for_savings,
    input_cost_usd,
    kv_bytes_per_sequence,
    kv_bytes_per_token,
    kv_budget_bytes,
    max_concurrent,
    output_cost_usd,
    p50_latency_s,
    savings_vs_baseline,
    total_monthly_usd,
    weight_bytes,
)

GIB = 2**30


# --- KV-cache anchors (7B GQA: 32 layers, 8 KV heads, head_dim 128) --------

def test_kv_bytes_per_token_anchor():
    spec = default_model()
    # 2 (K+V) * 32 * 8 * 128 * 2 B = 131_072 B = 128 KiB per token
    assert kv_bytes_per_token(spec) == 131_072


def test_kv_bytes_per_sequence_4k_anchor():
    spec = default_model()
    # 131_072 * 4096 = 536_870_912 B = 512 MiB per sequence
    assert kv_bytes_per_sequence(spec, 4096) == 512 * 2**20


def test_weight_bytes_anchor():
    assert weight_bytes(default_model()) == 14e9


def test_kv_budget_and_concurrency_anchor():
    spec = default_model()
    budget = 24 * GIB - 14e9 - 2 * GIB
    assert kv_budget_bytes(spec) == budget
    # floor(9_622_320_128 / 536_870_912) = 17 concurrent 4k sequences
    assert max_concurrent(spec, 4096) == 17
    assert max_concurrent(spec, 4096) == math.floor(budget / (512 * 2**20))


def test_int8_weights_double_kv_headroom():
    spec = default_model()
    # int8 weights: 24GiB - 7GB - 2GiB = 16_622_320_128 B -> floor(/512MiB) = 30
    assert concurrency_for_level(spec, 4096, "int8") == 30
    # int4 weights: 24GiB - 3.5GB - 2GiB -> floor = 37
    assert concurrency_for_level(spec, 4096, "int4") == 37
    assert concurrency_for_level(spec, 4096, "fp16") == 17


def test_concurrency_zero_when_budget_too_small():
    spec = default_model()
    assert max_concurrent(spec, 4096, kv_budget=512 * 2**20 - 1) == 0
    assert max_concurrent(spec, 4096, kv_budget=0) == 0


def test_quant_level_tables():
    assert QUANT_LEVELS == {"fp16": 2.0, "int8": 1.0, "int4": 0.5}
    assert QUALITY_PENALTY["int4"] == 0.02
    with pytest.raises(ValueError):
        concurrency_for_level(default_model(), 4096, "int2")


# --- Cost anchors (1M req/mo, 2k+500 tok, $3/$15 per Mtok) -----------------

def test_baseline_cost_anchor():
    w, p = default_workload(), default_prices()
    # input: 2000 * 3 / 1e6 = 0.006 ; output: 500 * 15 / 1e6 = 0.0075
    assert input_cost_usd(w, p) == pytest.approx(6_000.0)
    assert output_cost_usd(w, p) == pytest.approx(7_500.0)
    assert total_monthly_usd(w, p) == pytest.approx(13_500.0)
    assert cost_per_request_usd(w, p) == pytest.approx(0.0135)


def test_cache_50_anchor():
    w, p = default_workload(), default_prices()
    w50 = Workload(w.requests_per_month, w.prompt_tokens, w.output_tokens, cache_hit_rate=0.5)
    # input * (0.5 + 0.5*0.1) = 0.55 -> 3300 ; total = 10_800 ; /1e6 = 0.0108
    assert cost_per_request_usd(w50, p) == pytest.approx(0.0108)
    assert savings_vs_baseline(w50, p, 13_500.0) == pytest.approx(0.2)


def test_break_even_hit_rate_exact():
    w, p = default_workload(), default_prices()
    # savings(h) = h * 0.9 * 6000 / 13500 = h * 0.4 -> 20% savings at h = 0.5
    assert hit_rate_for_savings(w, p, 0.2) == pytest.approx(0.5)
    assert hit_rate_for_savings(w, p, 0.0) == pytest.approx(0.0)
    with pytest.raises(ValueError):
        hit_rate_for_savings(w, p, 0.95)  # max savings is 40%


def test_batch_4_anchor():
    w, p = default_workload(), default_prices()
    w4 = Workload(w.requests_per_month, w.prompt_tokens, w.output_tokens, batch_size=4)
    p4 = PriceSheet(batch_multiplier=0.5)
    # cost halves exactly; latency grows by (1 + 3*0.1) = 1.3x
    assert cost_per_request_usd(w4, p4) == pytest.approx(0.5 * 0.0135)
    assert p50_latency_s(w4, p4) == pytest.approx(1.3 * p50_latency_s(w, p))


def test_latency_anchor():
    w, p = default_workload(), default_prices()
    # prefill 2000/20000 = 0.1 s ; decode 500/1500 = 0.3333 s
    assert p50_latency_s(w, p) == pytest.approx(0.1 + 500 / 1500)


def test_quality_adjusted_cost_anchor():
    w, p = default_workload(), default_prices()
    assert cost_per_effective_request_usd(w, p, QUALITY_PENALTY["int4"]) == pytest.approx(
        0.0135 / 0.98
    )
    with pytest.raises(ValueError):
        cost_per_effective_request_usd(w, p, 1.0)


# --- Validation --------------------------------------------------------------

@pytest.mark.parametrize("kwargs", [
    {"n_params": 0},
    {"n_layers": 0},
    {"n_kv_heads": 0},
    {"head_dim": 0},
    {"weight_bytes": 0},
    {"kv_bytes": -1},
    {"vram_total_bytes": 0},
    {"activation_margin_bytes": -1},
])
def test_model_validation(kwargs):
    base = dict(name="m", n_params=7_000_000_000, n_layers=32, n_kv_heads=8, head_dim=128)
    base.update(kwargs)
    with pytest.raises(ValueError):
        ModelSpec(**base)


@pytest.mark.parametrize("kwargs", [
    {"input_usd_per_mtok": -1},
    {"cache_hit_multiplier": 0.0},
    {"cache_hit_multiplier": 1.5},
    {"batch_multiplier": 0.0},
    {"prefill_tps": 0},
    {"decode_tps": -5},
    {"batch_queue_factor": -0.1},
])
def test_price_validation(kwargs):
    with pytest.raises(ValueError):
        PriceSheet(**kwargs)


@pytest.mark.parametrize("kwargs", [
    {"requests_per_month": 0},
    {"prompt_tokens": -1},
    {"output_tokens": -1},
    {"cache_hit_rate": 1.5},
    {"cache_hit_rate": -0.1},
    {"batch_size": 0},
])
def test_workload_validation(kwargs):
    base = dict(requests_per_month=1, prompt_tokens=10, output_tokens=5)
    base.update(kwargs)
    with pytest.raises(ValueError):
        Workload(**base)


def test_seq_len_validation():
    with pytest.raises(ValueError):
        kv_bytes_per_sequence(default_model(), 0)


# --- Suite-level invariants ---------------------------------------------------

def test_suite_shape_and_order():
    results = evaluate_suite()
    assert len(results) == 7
    assert [r.name for r in results] == [
        "baseline",
        "prompt-cache-50",
        "prompt-cache-90",
        "batch-4",
        "weights-int8",
        "weights-int4",
        "combined",
    ]
    by_name = {r.name: r for r in results}
    assert by_name["baseline"].savings_pct == pytest.approx(0.0)
    assert by_name["baseline"].max_concurrent == 17
    assert by_name["weights-int8"].max_concurrent == 30
    assert by_name["weights-int4"].max_concurrent == 37
    assert by_name["prompt-cache-50"].cost_per_request_usd == pytest.approx(0.0108)
    assert by_name["batch-4"].cost_per_request_usd == pytest.approx(0.5 * 0.0135)
    assert by_name["combined"].cost_per_request_usd == pytest.approx(0.00432)
    # combined is the cheapest scenario in the suite
    assert min(results, key=lambda r: r.cost_per_request_usd).name == "combined"
    # every scenario has non-negative cost, sane latency, positive concurrency
    for r in results:
        assert r.monthly_cost_usd > 0
        assert r.p50_latency_s > 0
        assert r.max_concurrent >= 1
