#!/usr/bin/env python3
"""Reproducible LLM Serving Roofline & KV-Cache Simulator CLI.

Pure Python stdlib analytical roofline model comparing NVFP4, DFlash-2,
R9700-class RDNA4, and DGX-class serving envelopes across:
  - context length (tokens)
  - concurrency (1..32 streams)
  - prefix cache hit rate (0..98%)
  - average output tokens per turn
  - decode share / continuous-batching weight (0.15..1.00)

Computes KV cache footprint (GiB), compute-vs-bandwidth roofline knee
(FLOP/byte), steady-state aggregate & per-stream tok/s, turns/hr, and
time-to-first-token (TTFT ms) curves.

Schema: l3-portfolio/llm-serving-roofline/v1. Zero external deps, offline.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from typing import Any, Sequence

SCHEMA_VERSION = "l3-portfolio/llm-serving-roofline/v1"
GIB = 1024 ** 3


@dataclass(frozen=True)
class HardwareProfile:
    """Analytical serving profile for a GPU / serving stack preset."""

    id: str
    name: str
    short_label: str
    stack_tag: str
    vram_gib: float
    bandwidth_gbps: float
    peak_tflops: float
    active_params_b: float
    weight_dtype_bytes: float
    active_weights_gib: float
    runtime_overhead_gib: float
    num_layers: int
    num_q_heads: int
    num_kv_heads: int
    head_dim: int
    kv_dtype_bytes: float
    spec_decode_max_boost: float
    prefill_efficiency: float
    decode_efficiency: float
    base_dispatch_ms: float
    notes: str


HARDWARE_PROFILES: dict[str, HardwareProfile] = {
    "r9700_dflash2": HardwareProfile(
        id="r9700_dflash2",
        name="R9700 + DFlash-2 (RDNA4 32 GB MoE)",
        short_label="R9700 + DFlash-2",
        stack_tag="RDNA4 · Q4/FP8 MoE · DFlash-2",
        vram_gib=32.0,
        bandwidth_gbps=640.0,
        peak_tflops=192.0,
        active_params_b=3.0,
        weight_dtype_bytes=0.55,
        active_weights_gib=17.5,
        runtime_overhead_gib=1.2,
        num_layers=40,
        num_q_heads=32,
        num_kv_heads=8,
        head_dim=128,
        kv_dtype_bytes=1.0,
        spec_decode_max_boost=1.85,
        prefill_efficiency=0.58,
        decode_efficiency=0.72,
        base_dispatch_ms=14.0,
        notes="35B-A3B sparse MoE with NVMe PLE offload, unified FP8 KV pool, and DFlash-2 speculative decoding.",
    ),
    "nvfp4_workstation": HardwareProfile(
        id="nvfp4_workstation",
        name="NVFP4 Workstation (32 GB · 1.79 TB/s)",
        short_label="NVFP4 32 GB",
        stack_tag="Blackwell · NVFP4 · FP8 KV",
        vram_gib=32.0,
        bandwidth_gbps=1792.0,
        peak_tflops=838.0,
        active_params_b=8.0,
        weight_dtype_bytes=0.55,
        active_weights_gib=18.2,
        runtime_overhead_gib=1.4,
        num_layers=36,
        num_q_heads=32,
        num_kv_heads=8,
        head_dim=128,
        kv_dtype_bytes=1.0,
        spec_decode_max_boost=1.45,
        prefill_efficiency=0.66,
        decode_efficiency=0.76,
        base_dispatch_ms=9.5,
        notes="High-bandwidth 32 GB Blackwell-class workstation running NVFP4 weights with FP8 paged KV cache.",
    ),
    "dgx_spark_nvfp4": HardwareProfile(
        id="dgx_spark_nvfp4",
        name="DGX Spark-Class Unified NVFP4 (128 GB)",
        short_label="DGX Spark NVFP4",
        stack_tag="Unified 128 GB · NVFP4 · Long-Ctx",
        vram_gib=128.0,
        bandwidth_gbps=273.0,
        peak_tflops=500.0,
        active_params_b=8.0,
        weight_dtype_bytes=0.55,
        active_weights_gib=42.0,
        runtime_overhead_gib=4.0,
        num_layers=64,
        num_q_heads=64,
        num_kv_heads=8,
        head_dim=128,
        kv_dtype_bytes=1.0,
        spec_decode_max_boost=1.35,
        prefill_efficiency=0.60,
        decode_efficiency=0.74,
        base_dispatch_ms=16.0,
        notes="128 GB coherent unified-memory desktop supercomputer: huge KV headroom, low memory bandwidth ceiling.",
    ),
    "dgx_b200_nvfp4": HardwareProfile(
        id="dgx_b200_nvfp4",
        name="DGX B200-Class NVFP4 Server (180 GB · 8 TB/s)",
        short_label="DGX B200 NVFP4",
        stack_tag="HBM3e · NVFP4 Tensor · High-Batch",
        vram_gib=180.0,
        bandwidth_gbps=8000.0,
        peak_tflops=4480.0,
        active_params_b=14.0,
        weight_dtype_bytes=0.55,
        active_weights_gib=54.0,
        runtime_overhead_gib=6.0,
        num_layers=64,
        num_q_heads=64,
        num_kv_heads=8,
        head_dim=128,
        kv_dtype_bytes=1.0,
        spec_decode_max_boost=1.30,
        prefill_efficiency=0.70,
        decode_efficiency=0.78,
        base_dispatch_ms=6.0,
        notes="Datacenter HBM3e NVFP4 node built for high-concurrency serving with deep prefix-cache headroom.",
    ),
}

PROFILE_ORDER: tuple[str, ...] = (
    "r9700_dflash2",
    "nvfp4_workstation",
    "dgx_spark_nvfp4",
    "dgx_b200_nvfp4",
)

MIN_CONTEXT_TOKENS = 512
MIN_CONCURRENCY = 1
MAX_CONCURRENCY = 32
MIN_DECODE_SHARE = 0.15
MIN_OUTPUT_TOKENS = 16


def validate_inputs(
    *,
    context_tokens: int,
    concurrency: int,
    prefix_cache_hit_pct: float,
    avg_output_tokens: int,
    decode_share: float,
) -> None:
    """Reject out-of-range workload inputs at the CLI/report boundary.

    Wave 465: previously every out-of-range value was silently clamped in
    evaluate_point, so `--concurrency 0` or `--context -1000` exited 0 with
    plausible-looking output for the wrong operating point. A reproducible
    analytical CLI must refuse garbage loudly instead. The clamp math stays
    in evaluate_point as a library safety net for programmatic callers.
    """
    errors: list[str] = []

    def _as_int(value: Any) -> int | None:
        try:
            f = float(value)
        except (TypeError, ValueError):
            return None
        return int(f) if math.isfinite(f) and f == int(f) else None

    conc_i = _as_int(concurrency)
    if conc_i is None:
        errors.append(f"concurrency must be an integer, got {concurrency!r}")
    elif not MIN_CONCURRENCY <= conc_i <= MAX_CONCURRENCY:
        errors.append(
            f"concurrency must be an integer in [{MIN_CONCURRENCY}, {MAX_CONCURRENCY}], got {concurrency!r}"
        )
    ctx_i = _as_int(context_tokens)
    if ctx_i is None:
        errors.append(f"context tokens must be an integer, got {context_tokens!r}")
    elif ctx_i < MIN_CONTEXT_TOKENS:
        errors.append(f"context tokens must be >= {MIN_CONTEXT_TOKENS}, got {context_tokens!r}")
    hit = float(prefix_cache_hit_pct)
    if not math.isfinite(hit) or not 0.0 <= hit <= 98.0:
        errors.append(f"prefix cache hit rate must be finite and within [0, 98], got {prefix_cache_hit_pct!r}")
    out_i = _as_int(avg_output_tokens)
    if out_i is None:
        errors.append(f"average output tokens must be an integer, got {avg_output_tokens!r}")
    elif out_i < MIN_OUTPUT_TOKENS:
        errors.append(f"average output tokens must be >= {MIN_OUTPUT_TOKENS}, got {avg_output_tokens!r}")
    share = float(decode_share)
    if not math.isfinite(share) or not MIN_DECODE_SHARE <= share <= 1.0:
        errors.append(f"decode share must be finite and within [{MIN_DECODE_SHARE}, 1.0], got {decode_share!r}")
    if errors:
        raise ValueError("; ".join(errors))


def kv_bytes_per_token(profile: HardwareProfile) -> float:
    """Exact K+V bytes stored per token for GQA/MHA attention."""
    return 2.0 * profile.num_layers * profile.num_kv_heads * profile.head_dim * profile.kv_dtype_bytes


def roofline_knee(profile: HardwareProfile) -> float:
    """Compute-vs-bandwidth roofline knee in FLOP/byte."""
    return (profile.peak_tflops * 1e12) / (profile.bandwidth_gbps * 1e9)


def evaluate_point(
    profile: HardwareProfile,
    *,
    context_tokens: int,
    concurrency: int,
    prefix_cache_hit_pct: float,
    avg_output_tokens: int,
    decode_share: float,
) -> dict[str, Any]:
    """Evaluate one operating point on the analytical serving roofline."""
    ctx = max(MIN_CONTEXT_TOKENS, int(context_tokens))
    conc = max(MIN_CONCURRENCY, min(MAX_CONCURRENCY, int(concurrency)))
    hit_frac = max(0.0, min(0.99, float(prefix_cache_hit_pct) / 100.0))
    out_tok = max(MIN_OUTPUT_TOKENS, int(avg_output_tokens))
    dec_share = max(MIN_DECODE_SHARE, min(1.0, float(decode_share)))

    kv_bpt = kv_bytes_per_token(profile)
    shared_prefix_tokens = ctx * hit_frac
    unshared_prompt_tokens = ctx * (1.0 - hit_frac)
    per_stream_unshared_tokens = unshared_prompt_tokens + out_tok

    shared_kv_gib = (shared_prefix_tokens * kv_bpt) / GIB
    unshared_kv_gib = (conc * per_stream_unshared_tokens * kv_bpt) / GIB
    kv_total_gib = shared_kv_gib + unshared_kv_gib
    total_vram_gib = profile.active_weights_gib + kv_total_gib + profile.runtime_overhead_gib
    vram_headroom_gib = profile.vram_gib - total_vram_gib

    if vram_headroom_gib < 0.0:
        vram_status = "OOM_EVICTION_RISK"
    elif vram_headroom_gib < 2.0:
        vram_status = "TIGHT_HEADROOM"
    else:
        vram_status = "HEALTHY"

    knee = roofline_knee(profile)

    # Active decode arithmetic intensity at current concurrency
    mean_seq_len = ctx + 0.5 * out_tok
    weight_bytes_read = profile.active_params_b * 1e9 * profile.weight_dtype_bytes
    kv_bytes_read = conc * mean_seq_len * kv_bpt
    total_bytes_per_step = weight_bytes_read + kv_bytes_read

    proj_flops = 2.0 * profile.active_params_b * 1e9 * conc
    attn_flops = 4.0 * profile.num_layers * profile.num_q_heads * profile.head_dim * conc * mean_seq_len
    decode_flops_per_step = proj_flops + attn_flops

    arithmetic_intensity = decode_flops_per_step / max(1.0, total_bytes_per_step)
    regime = "COMPUTE_BOUND" if arithmetic_intensity >= knee else "MEMORY_BOUND"

    # Bandwidth-limited and compute-limited decode throughput (aggregate tok/s)
    bw_bytes_s = profile.bandwidth_gbps * 1e9 * profile.decode_efficiency
    compute_flops_s = profile.peak_tflops * 1e12 * profile.decode_efficiency

    bw_steps_s = bw_bytes_s / max(1.0, total_bytes_per_step)
    comp_steps_s = compute_flops_s / max(1.0, decode_flops_per_step)
    base_steps_s = min(bw_steps_s, comp_steps_s)

    # Speculative decoding gain tapers smoothly as batch concurrency rises
    spec_taper = 1.0 / (1.0 + 0.18 * (conc - 1))
    effective_spec_boost = 1.0 + (profile.spec_decode_max_boost - 1.0) * spec_taper

    # Continuous-batching decode allocation scales steady decode capacity
    batch_factor = 0.55 + 0.45 * dec_share
    raw_agg_tok_s = base_steps_s * conc * effective_spec_boost * batch_factor

    # If VRAM headroom < 0, model host-swap / KV eviction throttling visibly
    eviction_penalty = 1.0
    if vram_headroom_gib < 0.0:
        overflow_ratio = abs(vram_headroom_gib) / max(1.0, profile.vram_gib)
        eviction_penalty = max(0.18, 1.0 / (1.0 + 4.5 * overflow_ratio))

    steady_agg_tok_s = raw_agg_tok_s * eviction_penalty
    per_stream_tok_s = steady_agg_tok_s / conc

    # Prefill & TTFT (ms)
    uncached_prefill_tokens = max(1.0, unshared_prompt_tokens)
    prefill_flops = (
        2.0 * profile.active_params_b * 1e9 * uncached_prefill_tokens
        + 4.0 * profile.num_layers * profile.num_q_heads * profile.head_dim * uncached_prefill_tokens * (0.5 * ctx)
    )
    prefill_compute_ms = (prefill_flops / (profile.peak_tflops * 1e12 * profile.prefill_efficiency)) * 1000.0
    # Chunked-prefill / decode-share contention rises with concurrency and decode_share
    queue_contention = 1.0 + 0.12 * (conc - 1) * dec_share
    eviction_ttft_mult = 1.0 / eviction_penalty if vram_headroom_gib < 0.0 else 1.0
    ttft_ms = (profile.base_dispatch_ms + prefill_compute_ms * queue_contention) * eviction_ttft_mult

    # End-to-end turn service time and steady-state turns/hr
    decode_time_s = out_tok / max(0.1, per_stream_tok_s)
    turn_service_s = (ttft_ms / 1000.0) + decode_time_s
    turns_per_hr = (3600.0 * conc) / max(0.01, turn_service_s)

    attainable_tflops = (decode_flops_per_step * base_steps_s * effective_spec_boost * batch_factor * eviction_penalty) / 1e12

    return {
        "profile_id": profile.id,
        "profile_name": profile.name,
        "short_label": profile.short_label,
        "stack_tag": profile.stack_tag,
        "inputs": {
            "context_tokens": ctx,
            "concurrency": conc,
            "prefix_cache_hit_pct": round(hit_frac * 100.0, 2),
            "avg_output_tokens": out_tok,
            "decode_share": round(dec_share, 3),
        },
        "vram": {
            "capacity_gib": round(profile.vram_gib, 2),
            "weights_gib": round(profile.active_weights_gib, 2),
            "runtime_overhead_gib": round(profile.runtime_overhead_gib, 2),
            "shared_prefix_kv_gib": round(shared_kv_gib, 3),
            "unshared_stream_kv_gib": round(unshared_kv_gib, 3),
            "kv_total_gib": round(kv_total_gib, 3),
            "total_vram_gib": round(total_vram_gib, 3),
            "headroom_gib": round(vram_headroom_gib, 3),
            "status": vram_status,
            "kv_kib_per_token": round(kv_bpt / 1024.0, 2),
        },
        "roofline": {
            "knee_flops_per_byte": round(knee, 2),
            "arithmetic_intensity": round(arithmetic_intensity, 2),
            "regime": regime,
            "peak_tflops": round(profile.peak_tflops, 2),
            "bandwidth_gbps": round(profile.bandwidth_gbps, 2),
            "attainable_tflops": round(min(profile.peak_tflops, attainable_tflops), 2),
            "effective_spec_boost": round(effective_spec_boost, 3),
        },
        "throughput": {
            "steady_agg_tok_s": round(steady_agg_tok_s, 2),
            "per_stream_tok_s": round(per_stream_tok_s, 2),
            "ttft_ms": round(ttft_ms, 2),
            "turn_service_s": round(turn_service_s, 3),
            "turns_per_hr": round(turns_per_hr, 1),
            "eviction_penalty": round(eviction_penalty, 3),
        },
    }


def sweep_concurrency(
    profile: HardwareProfile,
    *,
    context_tokens: int,
    prefix_cache_hit_pct: float,
    avg_output_tokens: int,
    decode_share: float,
    concurrencies: Sequence[int] = (1, 2, 4, 6, 8, 12, 16, 24, 32),
) -> list[dict[str, Any]]:
    """Compute concurrency sweep points for tradeoff curves."""
    points: list[dict[str, Any]] = []
    for c in concurrencies:
        res = evaluate_point(
            profile,
            context_tokens=context_tokens,
            concurrency=c,
            prefix_cache_hit_pct=prefix_cache_hit_pct,
            avg_output_tokens=avg_output_tokens,
            decode_share=decode_share,
        )
        points.append(
            {
                "concurrency": c,
                "steady_agg_tok_s": res["throughput"]["steady_agg_tok_s"],
                "per_stream_tok_s": res["throughput"]["per_stream_tok_s"],
                "ttft_ms": res["throughput"]["ttft_ms"],
                "turns_per_hr": res["throughput"]["turns_per_hr"],
                "kv_total_gib": res["vram"]["kv_total_gib"],
                "headroom_gib": res["vram"]["headroom_gib"],
                "vram_status": res["vram"]["status"],
                "arithmetic_intensity": res["roofline"]["arithmetic_intensity"],
                "regime": res["roofline"]["regime"],
            }
        )
    return points


def build_report(
    *,
    preset: str = "r9700_dflash2",
    context_tokens: int = 32768,
    concurrency: int = 4,
    prefix_cache_hit_pct: float = 85.0,
    avg_output_tokens: int = 512,
    decode_share: float = 0.70,
) -> dict[str, Any]:
    """Build full deterministic JSON report comparing all 4 hardware presets."""
    if preset not in HARDWARE_PROFILES:
        raise ValueError(f"Unknown preset {preset!r}. Choose from: {', '.join(PROFILE_ORDER)}")
    validate_inputs(
        context_tokens=context_tokens,
        concurrency=concurrency,
        prefix_cache_hit_pct=prefix_cache_hit_pct,
        avg_output_tokens=avg_output_tokens,
        decode_share=decode_share,
    )

    active_profile = HARDWARE_PROFILES[preset]
    comparisons = [
        evaluate_point(
            HARDWARE_PROFILES[pid],
            context_tokens=context_tokens,
            concurrency=concurrency,
            prefix_cache_hit_pct=prefix_cache_hit_pct,
            avg_output_tokens=avg_output_tokens,
            decode_share=decode_share,
        )
        for pid in PROFILE_ORDER
    ]
    sweep = sweep_concurrency(
        active_profile,
        context_tokens=context_tokens,
        prefix_cache_hit_pct=prefix_cache_hit_pct,
        avg_output_tokens=avg_output_tokens,
        decode_share=decode_share,
    )
    active_result = next(c for c in comparisons if c["profile_id"] == preset)
    return {
        "schema": SCHEMA_VERSION,
        "provenance": "ANALYTICAL_MODEL",
        "active_preset": preset,
        "active_result": active_result,
        "profile_comparison": comparisons,
        "concurrency_sweep": sweep,
    }


def render_markdown(report: dict[str, Any]) -> str:
    """Render deterministic Markdown summary table from a roofline report."""
    act = report["active_result"]
    inp = act["inputs"]
    lines = [
        "# LLM Serving Roofline & KV-Cache Report",
        "",
        f"- **Schema:** `{report['schema']}` (`{report['provenance']}`)",
        f"- **Workload:** context `{inp['context_tokens']:,}` tok · concurrency `{inp['concurrency']}` · "
        f"prefix cache `{inp['prefix_cache_hit_pct']:.1f}%` · output `{inp['avg_output_tokens']}` tok · "
        f"decode share `{inp['decode_share']:.2f}`",
        f"- **Active Preset:** {act['profile_name']} — `{act['roofline']['regime']}` "
        f"(AI `{act['roofline']['arithmetic_intensity']}` vs knee `{act['roofline']['knee_flops_per_byte']}` FLOP/B)",
        "",
        "## Hardware Comparison",
        "",
        "| Preset | KV Cache (GiB) | Headroom (GiB) | Knee (F/B) | Regime | Steady tok/s | TTFT (ms) | Turns/hr |",
        "| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |",
    ]
    for row in report["profile_comparison"]:
        lines.append(
            f"| {row['short_label']} | {row['vram']['kv_total_gib']:.2f} | "
            f"{row['vram']['headroom_gib']:+.2f} ({row['vram']['status']}) | "
            f"{row['roofline']['knee_flops_per_byte']:.1f} | {row['roofline']['regime']} | "
            f"{row['throughput']['steady_agg_tok_s']:.1f} | {row['throughput']['ttft_ms']:.1f} | "
            f"{row['throughput']['turns_per_hr']:.1f} |"
        )
    lines.extend(["", "## Concurrency Sweep (Active Preset)", "", "| Concurrency | Agg tok/s | Per-Stream tok/s | TTFT (ms) | Turns/hr | Headroom (GiB) |", "| ---: | ---: | ---: | ---: | ---: | ---: |"])
    for pt in report["concurrency_sweep"]:
        lines.append(
            f"| {pt['concurrency']} | {pt['steady_agg_tok_s']:.1f} | {pt['per_stream_tok_s']:.1f} | "
            f"{pt['ttft_ms']:.1f} | {pt['turns_per_hr']:.1f} | {pt['headroom_gib']:+.2f} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reproducible LLM Serving Roofline & KV-Cache CLI")
    parser.add_argument("--preset", choices=PROFILE_ORDER, default="r9700_dflash2", help="Hardware serving preset")
    parser.add_argument("--context", type=int, default=32768, help="Context length in tokens (default: 32768)")
    parser.add_argument("--concurrency", type=int, default=4, help="Concurrent streams 1..32 (default: 4)")
    parser.add_argument("--prefix-hit", type=float, default=85.0, help="Prefix cache hit rate 0..98%% (default: 85.0)")
    parser.add_argument("--output-tokens", type=int, default=512, help="Average output tokens per turn (default: 512)")
    parser.add_argument("--decode-share", type=float, default=0.70, help="Decode batching share 0.15..1.00 (default: 0.70)")
    parser.add_argument("--format", choices=("json", "markdown"), default="json", help="Output format")
    args = parser.parse_args(argv)

    try:
        report = build_report(
            preset=args.preset,
            context_tokens=args.context,
            concurrency=args.concurrency,
            prefix_cache_hit_pct=args.prefix_hit,
            avg_output_tokens=args.output_tokens,
            decode_share=args.decode_share,
        )
    except ValueError as exc:
        parser.exit(2, f"error: {exc}\n")
    if args.format == "markdown":
        sys.stdout.write(render_markdown(report))
    else:
        sys.stdout.write(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
