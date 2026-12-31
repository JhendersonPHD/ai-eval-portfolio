"""The default comparison suite: caching vs batching vs quantization."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .cost import (
    Workload,
    cost_per_effective_request_usd,
    cost_per_request_usd,
    p50_latency_s,
    savings_vs_baseline,
    total_monthly_usd,
)
from .kv_cache import max_concurrent
from .model import ModelSpec, PriceSheet

DEFAULT_SEQ_LEN = 4096


def default_model() -> ModelSpec:
    """7B-class GQA model (32 layers, 8 KV heads, head_dim 128) on a 24 GB card."""
    return ModelSpec(
        name="llm-judge-7b-gqa",
        n_params=7_000_000_000,
        n_layers=32,
        n_kv_heads=8,
        head_dim=128,
        weight_bytes=2.0,
        kv_bytes=2.0,
        vram_total_bytes=24 * 2**30,
        activation_margin_bytes=2 * 2**30,
    )


def default_prices() -> PriceSheet:
    return PriceSheet()


def default_workload() -> Workload:
    """1M requests/month, 2k prompt + 500 output tokens, no caching, batch 1."""
    return Workload(
        requests_per_month=1_000_000,
        prompt_tokens=2_000,
        output_tokens=500,
        cache_hit_rate=0.0,
        batch_size=1,
    )


@dataclass(frozen=True)
class ScenarioDef:
    name: str
    description: str
    cache_hit_rate: float = 0.0
    batch_size: int = 1
    batch_multiplier: float = 1.0
    weight_bytes: float = 2.0
    quality_penalty: float = 0.0


@dataclass(frozen=True)
class ScenarioResult:
    name: str
    description: str
    monthly_cost_usd: float
    cost_per_request_usd: float
    cost_per_effective_request_usd: float
    p50_latency_s: float
    max_concurrent: int
    savings_pct: float
    quality_penalty: float


SCENARIO_DEFS = (
    ScenarioDef("baseline", "no caching, batch 1, fp16 weights"),
    ScenarioDef("prompt-cache-50", "50% of prompt tokens served from cache", cache_hit_rate=0.5),
    ScenarioDef("prompt-cache-90", "90% cache hit rate on prompts", cache_hit_rate=0.9),
    ScenarioDef(
        "batch-4",
        "offline batching at 4 sequences, 0.5x cost, queueing latency",
        batch_size=4,
        batch_multiplier=0.5,
    ),
    ScenarioDef("weights-int8", "int8 weights free VRAM for the KV cache", weight_bytes=1.0),
    ScenarioDef(
        "weights-int4",
        "int4 weights + 2% effective-quality penalty",
        weight_bytes=0.5,
        quality_penalty=0.02,
    ),
    ScenarioDef(
        "combined",
        "90% cache hits + batch 4 + int8 weights",
        cache_hit_rate=0.9,
        batch_size=4,
        batch_multiplier=0.5,
        weight_bytes=1.0,
    ),
)


def evaluate_suite(
    model: ModelSpec | None = None,
    prices: PriceSheet | None = None,
    workload: Workload | None = None,
    seq_len: int = DEFAULT_SEQ_LEN,
) -> list[ScenarioResult]:
    """Evaluate every scenario; results are ordered as SCENARIO_DEFS."""
    model = default_model() if model is None else model
    prices = default_prices() if prices is None else prices
    workload = default_workload() if workload is None else workload

    baseline_total = total_monthly_usd(workload, prices)
    results: list[ScenarioResult] = []
    for spec_def in SCENARIO_DEFS:
        w = replace(
            workload,
            cache_hit_rate=spec_def.cache_hit_rate,
            batch_size=spec_def.batch_size,
        )
        p = replace(prices, batch_multiplier=spec_def.batch_multiplier)
        m = replace(model, weight_bytes=spec_def.weight_bytes)
        results.append(
            ScenarioResult(
                name=spec_def.name,
                description=spec_def.description,
                monthly_cost_usd=total_monthly_usd(w, p),
                cost_per_request_usd=cost_per_request_usd(w, p),
                cost_per_effective_request_usd=cost_per_effective_request_usd(
                    w, p, spec_def.quality_penalty
                ),
                p50_latency_s=p50_latency_s(w, p),
                max_concurrent=max_concurrent(m, seq_len),
                savings_pct=100.0 * savings_vs_baseline(w, p, baseline_total),
                quality_penalty=spec_def.quality_penalty,
            )
        )
    return results
