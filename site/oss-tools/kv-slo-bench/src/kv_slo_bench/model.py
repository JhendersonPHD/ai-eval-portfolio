"""Trace data model, SLO config, and JSONL trace parsing."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Optional, Tuple

SCHEMA = "kv_slo_bench.v1"

_STR_FIELDS = ("request_id", "host", "model")
_INT_FIELDS = ("prompt_tokens", "output_tokens", "cached_tokens")
_FLOAT_FIELDS = ("ttft_ms", "latency_ms", "kv_cache_used", "kv_cache_total")
REQUIRED_FIELDS = _STR_FIELDS + _INT_FIELDS + _FLOAT_FIELDS

ZOO_BAD_JSON = "bad_json"
ZOO_BAD_FIELDS = "bad_fields"
ZOO_BAD_NUMBERS = "bad_numbers"
ZOO_BAD_CACHED = "bad_cached"


@dataclass(frozen=True)
class TraceRow:
    """One validated serving-trace row."""

    request_id: str
    host: str
    model: str
    prompt_tokens: int
    output_tokens: int
    cached_tokens: int
    ttft_ms: float
    latency_ms: float
    kv_cache_used: float
    kv_cache_total: float


@dataclass(frozen=True)
class SloConfig:
    """SLO thresholds. Violations are strict ``>``; pressure warnings are ``>=``."""

    ttft_slo_ms: float = 500.0
    tpot_slo_ms: float = 50.0
    pressure_warn_pct: float = 80.0


@dataclass(frozen=True)
class ParsedTrace:
    """Validated rows plus the rejection zoo and blank-line census."""

    rows: Tuple[TraceRow, ...]
    zoo: Tuple[Tuple[int, str], ...]  # (line_no, reason)
    blank_lines: int


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_row(obj: Any, line_no: int = 0) -> Tuple[Optional[TraceRow], Optional[str]]:
    """Validate one decoded JSON object.

    Returns ``(row, None)`` or ``(None, reason)``. Reason precedence, first
    wins: ``bad_fields`` > ``bad_numbers`` > ``bad_cached``.
    """
    if not isinstance(obj, dict):
        return None, ZOO_BAD_FIELDS
    for field in REQUIRED_FIELDS:
        if field not in obj:
            return None, ZOO_BAD_FIELDS
    for field in _STR_FIELDS:
        if not isinstance(obj[field], str):
            return None, ZOO_BAD_FIELDS
    for field in _INT_FIELDS:
        if not _is_int(obj[field]):
            return None, ZOO_BAD_FIELDS
    for field in _FLOAT_FIELDS:
        if not _is_num(obj[field]):
            return None, ZOO_BAD_NUMBERS
    coerced = dict(obj)
    for field in _FLOAT_FIELDS:
        coerced[field] = float(coerced[field])
    if coerced["latency_ms"] < coerced["ttft_ms"]:
        return None, ZOO_BAD_NUMBERS
    if coerced["kv_cache_total"] <= 0:
        return None, ZOO_BAD_NUMBERS
    if coerced["cached_tokens"] > coerced["prompt_tokens"]:
        return None, ZOO_BAD_CACHED
    row = TraceRow(
        request_id=coerced["request_id"],
        host=coerced["host"],
        model=coerced["model"],
        prompt_tokens=coerced["prompt_tokens"],
        output_tokens=coerced["output_tokens"],
        cached_tokens=coerced["cached_tokens"],
        ttft_ms=coerced["ttft_ms"],
        latency_ms=coerced["latency_ms"],
        kv_cache_used=coerced["kv_cache_used"],
        kv_cache_total=coerced["kv_cache_total"],
    )
    return row, None


def parse_trace_text(text: str) -> ParsedTrace:
    """Parse JSONL trace text into a :class:`ParsedTrace`."""
    rows = []
    zoo = []
    blanks = 0
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            blanks += 1
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            zoo.append((line_no, ZOO_BAD_JSON))
            continue
        row, reason = validate_row(obj, line_no=line_no)
        if row is not None:
            rows.append(row)
        else:
            zoo.append((line_no, reason))
    return ParsedTrace(rows=tuple(rows), zoo=tuple(zoo), blank_lines=blanks)