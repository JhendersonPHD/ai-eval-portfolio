"""Shared test helpers: src path bootstrap + demo fixture loader."""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from kv_slo_bench.model import ParsedTrace, TraceRow  # noqa: E402,F401
from kv_slo_bench.trace import FIXTURES, load_fixture, load_trace  # noqa: E402


def demo_parsed() -> ParsedTrace:
    return load_fixture()


def moe_parsed() -> ParsedTrace:
    """Sanitized real-shape MoE prefix-hit trace (w326 wave fixture)."""
    return load_trace(FIXTURES / "toad_moe_prefix_hit_trace.jsonl")