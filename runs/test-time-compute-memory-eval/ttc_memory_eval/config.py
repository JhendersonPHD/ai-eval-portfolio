"""Endpoint and runtime configuration for the TTC & Agentic Memory Eval Lab.

All endpoints use hostname-only local cluster names (`node-a`, `node-b`,
`node-c`) — zero raw RFC1918 IPv4 literals ever appear in source, fixtures,
or reports. Concurrency is strictly bounded (<= 2) to prevent starving active
multi-lane cluster slots.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

LAB_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = LAB_ROOT / "results"
CHARTS_DIR = LAB_ROOT / "charts"

DEFAULT_TOAD_HOSTS: Tuple[str, ...] = ("node-a", "node-b", "node-c")
DEFAULT_TOAD_PORT: int = 8082
DEFAULT_MODEL: str = "Qwen4-35B-A3B"
MAX_SAFE_CONCURRENCY: int = 2

# Reference pricing ($/1M tokens) for synthetic cloud-cost-equivalent Pareto curves
# (Actual local Qwen4-35B-A3B cluster cost is $0.00; frontier-equivalent USD/Mtok
# provides intuitive cost-per-correct-answer comparison for hiring/research rubrics).
LOCAL_CLUSTER_USD_PER_MTOK_IN: float = 0.0
LOCAL_CLUSTER_USD_PER_MTOK_OUT: float = 0.0
FRONTIER_EQ_USD_PER_MTOK_IN: float = 0.40   # Comparable mid-tier MoE API rate
FRONTIER_EQ_USD_PER_MTOK_OUT: float = 1.60


@dataclass(frozen=True)
class LabConfig:
    """Immutable configuration for live or deterministic offline replay runs."""

    hosts: Tuple[str, ...] = DEFAULT_TOAD_HOSTS
    port: int = DEFAULT_TOAD_PORT
    model: str = DEFAULT_MODEL
    max_concurrency: int = MAX_SAFE_CONCURRENCY
    timeout_s: float = 120.0
    seed: int = 20261218
    mode: str = "replay"  # "live" | "replay"
    replay_fixture_path: Path = RESULTS_DIR / "ci_replay_fixture.json"
    results_dir: Path = RESULTS_DIR
    charts_dir: Path = CHARTS_DIR

    def __post_init__(self) -> None:
        if self.max_concurrency < 1 or self.max_concurrency > MAX_SAFE_CONCURRENCY:
            raise ValueError(
                f"max_concurrency must be in [1, {MAX_SAFE_CONCURRENCY}] to protect cluster slots; "
                f"got {self.max_concurrency}"
            )
        if self.mode not in ("live", "replay"):
            raise ValueError(f"Unsupported mode: {self.mode!r}")

    @classmethod
    def from_env(cls, mode: str = "replay", max_concurrency: int = 2) -> "LabConfig":
        raw_hosts = os.environ.get("TOAD_EVAL_HOSTS", "").strip()
        if raw_hosts:
            hosts = tuple(h.strip() for h in raw_hosts.split(",") if h.strip())
        else:
            # Prefer node-a & node-b (lower active load) with node-c fallback
            hosts = ("node-a", "node-b")
        port = int(os.environ.get("TOAD_EVAL_PORT", str(DEFAULT_TOAD_PORT)))
        model = os.environ.get("TOAD_EVAL_MODEL", DEFAULT_MODEL)
        bounded = max(1, min(MAX_SAFE_CONCURRENCY, int(max_concurrency)))
        return cls(hosts=hosts, port=port, model=model, max_concurrency=bounded, mode=mode)

    def endpoint_url(self, host: str) -> str:
        return f"http://{host}:{self.port}/v1/chat/completions"
