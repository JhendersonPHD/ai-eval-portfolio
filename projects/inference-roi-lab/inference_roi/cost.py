"""Token-cost, latency and savings math for one workload on one price sheet.

Cost model (per month):

    input  = requests * prompt_tokens * ((1 - hit) + hit * cache_mult) / 1e6
             * input_usd_per_mtok
    output = requests * output_tokens / 1e6 * output_usd_per_mtok
    total  = (input + output) * batch_multiplier

Latency model (p50, documented heuristic):

    latency = (prompt_tokens / prefill_tps + output_tokens / decode_tps)
              * (1 + (batch_size - 1) * batch_queue_factor)
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from .model import PriceSheet


@dataclass(frozen=True)
class Workload:
    """Monthly traffic shape for one eval/serving workload."""

    requests_per_month: int
    prompt_tokens: int
    output_tokens: int
    cache_hit_rate: float = 0.0
    batch_size: int = 1

    def __post_init__(self) -> None:
        if self.requests_per_month < 1:
            raise ValueError("requests_per_month must be >= 1")
        if self.prompt_tokens < 0 or self.output_tokens < 0:
            raise ValueError("token counts must be >= 0")
        if not 0 <= self.cache_hit_rate <= 1:
            raise ValueError("cache_hit_rate must be in [0, 1]")
        if self.batch_size < 1:
            raise ValueError("batch_size must be >= 1")


def input_cost_usd(workload: Workload, prices: PriceSheet) -> float:
    effective = (1 - workload.cache_hit_rate) + workload.cache_hit_rate * prices.cache_hit_multiplier
    return (
        workload.requests_per_month
        * workload.prompt_tokens
        * effective
        / 1e6
        * prices.input_usd_per_mtok
    )


def output_cost_usd(workload: Workload, prices: PriceSheet) -> float:
    return workload.requests_per_month * workload.output_tokens / 1e6 * prices.output_usd_per_mtok


def total_monthly_usd(workload: Workload, prices: PriceSheet) -> float:
    return (input_cost_usd(workload, prices) + output_cost_usd(workload, prices)) * prices.batch_multiplier


def cost_per_request_usd(workload: Workload, prices: PriceSheet) -> float:
    return total_monthly_usd(workload, prices) / workload.requests_per_month


def p50_latency_s(workload: Workload, prices: PriceSheet) -> float:
    per_req = workload.prompt_tokens / prices.prefill_tps + workload.output_tokens / prices.decode_tps
    return per_req * (1 + (workload.batch_size - 1) * prices.batch_queue_factor)


def savings_vs_baseline(workload: Workload, prices: PriceSheet, baseline_total_usd: float) -> float:
    """Fraction of the baseline monthly spend this workload avoids (can be < 0)."""
    if baseline_total_usd == 0:
        return 0.0
    return 1.0 - total_monthly_usd(workload, prices) / baseline_total_usd


def hit_rate_for_savings(workload: Workload, prices: PriceSheet, target_savings: float) -> float:
    """Cache-hit rate that yields ``target_savings`` vs the no-cache baseline.

    Savings are linear in the hit rate, so this is exact:
    ``h* = target * baseline_total / ((1 - cache_mult) * input_spend_per_month)``.
    """
    if not 0 <= target_savings <= 1:
        raise ValueError("target_savings must be in [0, 1]")
    baseline = total_monthly_usd(replace(workload, cache_hit_rate=0.0), prices)
    denom = (
        workload.requests_per_month
        * workload.prompt_tokens
        * (1 - prices.cache_hit_multiplier)
        * prices.input_usd_per_mtok
        / 1e6
        * prices.batch_multiplier
    )
    if denom == 0:
        raise ValueError("no uncached input spend to discount")
    hit = target_savings * baseline / denom
    if not 0 <= hit <= 1:
        raise ValueError(
            f"target savings {target_savings:.3f} unreachable with hit_rate <= 1 (needs {hit:.3f})"
        )
    return hit


def cost_per_effective_request_usd(workload: Workload, prices: PriceSheet, quality_penalty: float) -> float:
    """Cost per unit of *effective* (quality-adjusted) output."""
    if not 0 <= quality_penalty < 1:
        raise ValueError("quality_penalty must be in [0, 1)")
    return cost_per_request_usd(workload, prices) / (1 - quality_penalty)
