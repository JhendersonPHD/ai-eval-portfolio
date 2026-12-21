"""Inference ROI Lab — token-cost and KV-cache ROI modeling.

Stdlib-only, deterministic toolkit comparing prompt caching, batching and
weight-quantization tradeoffs for LLM serving, with a self-contained
interactive HTML chart export.
"""
from .cost import (
    Workload,
    cost_per_effective_request_usd,
    cost_per_request_usd,
    hit_rate_for_savings,
    input_cost_usd,
    output_cost_usd,
    p50_latency_s,
    savings_vs_baseline,
    total_monthly_usd,
)
from .html_report import build_html
from .kv_cache import (
    concurrency_for_level,
    kv_bytes_per_sequence,
    kv_bytes_per_token,
    kv_budget_bytes,
    max_concurrent,
    weight_bytes,
)
from .model import (
    QUALITY_PENALTY,
    QUANT_LEVELS,
    ModelSpec,
    PriceSheet,
)
from .scenarios import (
    SCENARIO_DEFS,
    ScenarioResult,
    default_model,
    default_prices,
    default_workload,
    evaluate_suite,
)

__version__ = "1.0.0"

__all__ = [
    "QUALITY_PENALTY",
    "QUANT_LEVELS",
    "SCENARIO_DEFS",
    "ModelSpec",
    "PriceSheet",
    "ScenarioResult",
    "Workload",
    "build_html",
    "concurrency_for_level",
    "cost_per_effective_request_usd",
    "cost_per_request_usd",
    "default_model",
    "default_prices",
    "default_workload",
    "evaluate_suite",
    "hit_rate_for_savings",
    "input_cost_usd",
    "kv_bytes_per_sequence",
    "kv_bytes_per_token",
    "kv_budget_bytes",
    "max_concurrent",
    "output_cost_usd",
    "p50_latency_s",
    "savings_vs_baseline",
    "total_monthly_usd",
    "weight_bytes",
]
