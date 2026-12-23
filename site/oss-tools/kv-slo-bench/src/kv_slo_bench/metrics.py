"""Metric laws: percentiles, TPOT, prefix-hit rate, KV pressure, buckets, verdict."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

from .model import SloConfig, TraceRow


def percentile(vals: Sequence[float], q: float) -> Optional[float]:
    """Nearest-rank percentile: ``idx = ceil(q/100*n) - 1``, clamped.

    Empty input returns ``None``.
    """
    n = len(vals)
    if n == 0:
        return None
    idx = math.ceil(q / 100.0 * n) - 1
    idx = max(0, min(n - 1, idx))
    return sorted(vals)[idx]


def summarize(vals: Sequence[float]) -> Dict[str, Any]:
    """mean / p50 / p95 / p99 / max, each rounded to 1 decimal."""
    n = len(vals)
    if n == 0:
        return {"n": 0, "mean": None, "p50": None, "p95": None, "p99": None, "max": None}
    ordered = sorted(vals)
    return {
        "n": n,
        "mean": round(sum(ordered) / n, 1),
        "p50": round(percentile(ordered, 50.0), 1),
        "p95": round(percentile(ordered, 95.0), 1),
        "p99": round(percentile(ordered, 99.0), 1),
        "max": round(ordered[-1], 1),
    }


def tpot_ms(row: TraceRow) -> Optional[float]:
    """Time per output token: ``(latency - ttft) / (output_tokens - 1)``.

    ``None`` when ``output_tokens < 2`` (single-token requests have no
    per-token decode segment).
    """
    if row.output_tokens < 2:
        return None
    return round((row.latency_ms - row.ttft_ms) / (row.output_tokens - 1), 2)


def prefix_hit_rate(row: TraceRow) -> float:
    """``cached_tokens / prompt_tokens``, rounded to 4 decimals."""
    if row.prompt_tokens <= 0:
        return 0.0
    return round(row.cached_tokens / row.prompt_tokens, 4)


def kv_pressure_pct(row: TraceRow) -> float:
    """``100 * kv_cache_used / kv_cache_total``, rounded to 1 decimal."""
    return round(100.0 * row.kv_cache_used / row.kv_cache_total, 1)


def prefix_buckets(rows: Sequence[TraceRow], k: int = 4) -> List[Dict[str, Any]]:
    """Rank-quartile prefix-hit buckets by ``(prompt_tokens, request_id)``.

    Contiguous ``(n*i)//k`` splits; each bucket reports its mean prefix-hit
    rate rounded to 4 decimals (``None`` when empty).
    """
    ordered = sorted(rows, key=lambda r: (r.prompt_tokens, r.request_id))
    n = len(ordered)
    out: List[Dict[str, Any]] = []
    for i in range(k):
        lo = (n * i) // k
        hi = (n * (i + 1)) // k
        chunk = ordered[lo:hi]
        mean_hit = (
            round(sum(prefix_hit_rate(r) for r in chunk) / len(chunk), 4) if chunk else None
        )
        out.append({"bucket": i + 1, "requests": len(chunk), "mean_hit_rate": mean_hit})
    return out


def prefix_degraded(buckets: Sequence[Dict[str, Any]]) -> bool:
    """True iff the last non-empty bucket mean is STRICTLY below the first."""
    hits = [b["mean_hit_rate"] for b in buckets if b["mean_hit_rate"] is not None]
    if len(hits) < 2:
        return False
    return hits[-1] < hits[0]


def enrich(row: TraceRow, cfg: SloConfig) -> Dict[str, Any]:
    """Per-row derived metrics and SLO flags (pure; no scrubbing)."""
    tpot = tpot_ms(row)
    return {
        "request_id": row.request_id,
        "host": row.host,
        "model": row.model,
        "prompt_tokens": row.prompt_tokens,
        "output_tokens": row.output_tokens,
        "cached_tokens": row.cached_tokens,
        "ttft_ms": row.ttft_ms,
        "latency_ms": row.latency_ms,
        "tpot_ms": tpot,
        "prefix_hit_rate": prefix_hit_rate(row),
        "kv_pressure_pct": kv_pressure_pct(row),
        "ttft_violation": row.ttft_ms > cfg.ttft_slo_ms,
        "tpot_violation": tpot is not None and tpot > cfg.tpot_slo_ms,
        "pressure_warning": kv_pressure_pct(row) >= cfg.pressure_warn_pct,
    }