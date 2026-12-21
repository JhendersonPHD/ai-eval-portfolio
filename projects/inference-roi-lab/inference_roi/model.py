"""Model shape + serving price specifications.

All numbers are plain floats/ints so the whole toolkit stays stdlib-only
and exactly reproducible. Quantization levels follow the common byte-per-
weight convention: fp16 = 2 B, int8 = 1 B, int4 = 0.5 B.
"""
from __future__ import annotations

from dataclasses import dataclass

# Bytes per weight parameter by quantization level.
QUANT_LEVELS = {"fp16": 2.0, "int8": 1.0, "int4": 0.5}

# Heuristic effective-quality cost of each level (fraction of output value
# lost). int8 is treated as lossless for eval-grade serving; int4 carries a
# small documented penalty. Pinned by tests, not physics.
QUALITY_PENALTY = {"fp16": 0.0, "int8": 0.0, "int4": 0.02}


@dataclass(frozen=True)
class ModelSpec:
    """Static shape of one served model plus its GPU memory budget."""

    name: str
    n_params: int
    n_layers: int
    n_kv_heads: int
    head_dim: int
    weight_bytes: float = 2.0
    kv_bytes: float = 2.0
    vram_total_bytes: int = 24 * 2**30
    activation_margin_bytes: int = 2 * 2**30

    def __post_init__(self) -> None:
        if self.n_params < 1:
            raise ValueError("n_params must be >= 1")
        for field in ("n_layers", "n_kv_heads", "head_dim"):
            if getattr(self, field) < 1:
                raise ValueError(f"{field} must be >= 1")
        if self.weight_bytes <= 0:
            raise ValueError("weight_bytes must be > 0")
        if self.kv_bytes <= 0:
            raise ValueError("kv_bytes must be > 0")
        if self.vram_total_bytes <= 0:
            raise ValueError("vram_total_bytes must be > 0")
        if self.activation_margin_bytes < 0:
            raise ValueError("activation_margin_bytes must be >= 0")


@dataclass(frozen=True)
class PriceSheet:
    """API prices and serving-speed assumptions (documented heuristics)."""

    input_usd_per_mtok: float = 3.0
    output_usd_per_mtok: float = 15.0
    cache_hit_multiplier: float = 0.1   # cached input token costs this x list
    batch_multiplier: float = 1.0       # batched-serving cost discount
    prefill_tps: float = 20_000.0       # prompt tokens / second
    decode_tps: float = 1_500.0         # output tokens / second (one stream)
    batch_queue_factor: float = 0.1     # extra latency fraction per extra
    #                                      concurrent sequence (heuristic)

    def __post_init__(self) -> None:
        if self.input_usd_per_mtok < 0 or self.output_usd_per_mtok < 0:
            raise ValueError("prices must be >= 0")
        if not 0 < self.cache_hit_multiplier <= 1:
            raise ValueError("cache_hit_multiplier must be in (0, 1]")
        if not 0 < self.batch_multiplier <= 1:
            raise ValueError("batch_multiplier must be in (0, 1]")
        if self.prefill_tps <= 0 or self.decode_tps <= 0:
            raise ValueError("throughputs must be > 0")
        if self.batch_queue_factor < 0:
            raise ValueError("batch_queue_factor must be >= 0")
