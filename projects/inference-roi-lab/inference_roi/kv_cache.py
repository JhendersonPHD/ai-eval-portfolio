"""KV-cache memory model and concurrency headroom.

Standard GQA KV-cache sizing (see enzu.com/kv-cache-memory.php and
fanout.sh/blog/kv-cache-formula-llm-inference-memory):

    bytes/token = 2 * n_layers * n_kv_heads * head_dim * kv_bytes

(the 2 covers the K and V tensors). Weight quantization does not shrink the
KV cache itself, but it frees VRAM, which raises the KV budget and therefore
the number of concurrent sequences that fit.
"""
from __future__ import annotations

from dataclasses import replace
from math import floor

from .model import QUANT_LEVELS, ModelSpec


def weight_bytes(spec: ModelSpec) -> float:
    """VRAM held by model weights, in bytes."""
    return spec.n_params * spec.weight_bytes


def kv_bytes_per_token(spec: ModelSpec) -> float:
    """KV-cache bytes consumed by one token of one sequence."""
    return 2 * spec.n_layers * spec.n_kv_heads * spec.head_dim * spec.kv_bytes


def kv_bytes_per_sequence(spec: ModelSpec, seq_len: int) -> float:
    """KV-cache bytes for one sequence at ``seq_len`` tokens."""
    if seq_len < 1:
        raise ValueError("seq_len must be >= 1")
    return kv_bytes_per_token(spec) * seq_len


def kv_budget_bytes(spec: ModelSpec) -> float:
    """VRAM left for KV caches after weights and the activation margin."""
    return spec.vram_total_bytes - weight_bytes(spec) - spec.activation_margin_bytes


def max_concurrent(spec: ModelSpec, seq_len: int, kv_budget: float | None = None) -> int:
    """How many full-length sequences fit in the KV budget (0 if none)."""
    budget = kv_budget_bytes(spec) if kv_budget is None else kv_budget
    per_seq = kv_bytes_per_sequence(spec, seq_len)
    if budget <= 0:
        return 0
    return floor(budget / per_seq)


def concurrency_for_level(spec: ModelSpec, seq_len: int, level: str) -> int:
    """Concurrency when weights use quantization ``level`` (frees VRAM)."""
    if level not in QUANT_LEVELS:
        raise ValueError(f"unknown quant level {level!r}; use {sorted(QUANT_LEVELS)}")
    return max_concurrent(replace(spec, weight_bytes=QUANT_LEVELS[level]), seq_len)
