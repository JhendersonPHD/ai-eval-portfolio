#!/usr/bin/env python3
"""Derive site/kv-slo-cliff-data.js from the kv-slo-bench MoE prefix-hit fixture.

Zero-dependency builder for the CS 31 interactive SLO-cliff preview card.
Mirrors the kv-slo-bench metric laws (source of truth:
``../oss-tools/kv-slo-bench/src/kv_slo_bench/`` metrics.py + model.py +
report.py):

* ``tpot_ms = (latency_ms - ttft_ms) / (output_tokens - 1)``, ``None`` when
  ``output_tokens < 2``, rounded to 2 decimals;
* ``prefix_hit_rate = cached_tokens / prompt_tokens`` (``0.0`` when
  ``prompt_tokens <= 0``), rounded to 4 decimals;
* ``kv_pressure_pct = 100 * kv_cache_used / kv_cache_total``, 1 decimal;
* rejection-zoo precedence ``bad_json`` > ``bad_fields`` > ``bad_numbers`` >
  ``bad_cached`` (first wins); ``latency_ms < ttft_ms`` or
  ``kv_cache_total <= 0`` are ``bad_numbers``;
* rank-quartile prefix buckets by ``(prompt_tokens, request_id)`` with
  contiguous ``(n*i)//k`` splits; ``prefix_degraded`` iff the last non-empty
  bucket mean is STRICTLY below the first;
* verdict: ``VIOLATED`` on any strict TTFT/TPOT SLO breach, else
  ``DEGRADED`` on any inclusive pressure warning (``>= 80%``) or prefix
  degradation, else ``OK``.

Percentiles: nearest-rank, ``idx = ceil(q/100*n) - 1`` (clamped).

Run with ``--check`` to verify the emitted file is current (rc 0 = in sync,
rc 1 = stale). Deterministic; pure stdlib; no network.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "kv-slo-cliff-data.js"
DEFAULT_FIXTURE = (
    ROOT.parent
    / "oss-tools"
    / "kv-slo-bench"
    / "src"
    / "kv_slo_bench"
    / "fixtures"
    / "toad_moe_prefix_hit_trace.jsonl"
)
SCHEMA = "l3-portfolio/kv-slo-cliff/v1"

SLO_DEFAULTS = {"ttft_slo_ms": 500.0, "tpot_slo_ms": 50.0, "pressure_warn_pct": 80.0}

_STR_FIELDS = ("request_id", "host", "model")
_INT_FIELDS = ("prompt_tokens", "output_tokens", "cached_tokens")
_FLOAT_FIELDS = ("ttft_ms", "latency_ms", "kv_cache_used", "kv_cache_total")
REQUIRED_FIELDS = _STR_FIELDS + _INT_FIELDS + _FLOAT_FIELDS


def _is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_row(obj: Any) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Mirror of kv_slo_bench.model.validate_row -> (row dict, reason)."""
    if not isinstance(obj, dict):
        return None, "bad_fields"
    for field in REQUIRED_FIELDS:
        if field not in obj:
            return None, "bad_fields"
    for field in _STR_FIELDS:
        if not isinstance(obj[field], str):
            return None, "bad_fields"
    for field in _INT_FIELDS:
        if not _is_int(obj[field]):
            return None, "bad_fields"
    for field in _FLOAT_FIELDS:
        if not _is_num(obj[field]):
            return None, "bad_numbers"
    coerced = dict(obj)
    for field in _FLOAT_FIELDS:
        coerced[field] = float(coerced[field])
    if coerced["latency_ms"] < coerced["ttft_ms"]:
        return None, "bad_numbers"
    if coerced["kv_cache_total"] <= 0:
        return None, "bad_numbers"
    if coerced["cached_tokens"] > coerced["prompt_tokens"]:
        return None, "bad_cached"
    return coerced, None


def parse_trace_text(text: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], int]:
    """Mirror of kv_slo_bench.model.parse_trace_text -> (rows, zoo, blanks)."""
    rows: List[Dict[str, Any]] = []
    zoo: List[Dict[str, Any]] = []
    blanks = 0
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            blanks += 1
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            zoo.append({"line": line_no, "reason": "bad_json"})
            continue
        row, reason = validate_row(obj)
        if row is not None:
            rows.append(row)
        else:
            zoo.append({"line": line_no, "reason": reason})
    return rows, zoo, blanks


def tpot_ms(row: Dict[str, Any]) -> Optional[float]:
    if row["output_tokens"] < 2:
        return None
    return round((row["latency_ms"] - row["ttft_ms"]) / (row["output_tokens"] - 1), 2)


def prefix_hit_rate(row: Dict[str, Any]) -> float:
    if row["prompt_tokens"] <= 0:
        return 0.0
    return round(row["cached_tokens"] / row["prompt_tokens"], 4)


def kv_pressure_pct(row: Dict[str, Any]) -> float:
    return round(100.0 * row["kv_cache_used"] / row["kv_cache_total"], 1)


def percentile(vals: List[float], q: float) -> Optional[float]:
    n = len(vals)
    if n == 0:
        return None
    idx = math.ceil(q / 100.0 * n) - 1
    idx = max(0, min(n - 1, idx))
    return sorted(vals)[idx]


def summarize(vals: List[float]) -> Dict[str, Any]:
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


def prefix_buckets(rows: List[Dict[str, Any]], k: int = 4) -> List[Dict[str, Any]]:
    ordered = sorted(rows, key=lambda r: (r["prompt_tokens"], r["request_id"]))
    n = len(ordered)
    out: List[Dict[str, Any]] = []
    for i in range(k):
        lo = (n * i) // k
        hi = (n * (i + 1)) // k
        chunk = ordered[lo:hi]
        mean_hit = (
            round(sum(prefix_hit_rate(r) for r in chunk) / len(chunk), 4) if chunk else None
        )
        mean_prompt = (
            round(sum(r["prompt_tokens"] for r in chunk) / len(chunk), 1) if chunk else None
        )
        out.append(
            {
                "bucket": i + 1,
                "requests": len(chunk),
                "mean_hit_rate": mean_hit,
                "mean_prompt_tokens": mean_prompt,
            }
        )
    return out


def prefix_degraded(buckets: List[Dict[str, Any]]) -> bool:
    hits = [b["mean_hit_rate"] for b in buckets if b["mean_hit_rate"] is not None]
    if len(hits) < 2:
        return False
    return hits[-1] < hits[0]


def verdict_of(
    rows: List[Dict[str, Any]],
    cfg: Dict[str, float],
) -> Dict[str, Any]:
    ttft_viols = [r["request_id"] for r in rows if r["ttft_ms"] > cfg["ttft_slo_ms"]]
    tpot_viols = [
        r["request_id"]
        for r in rows
        if r["tpot_ms"] is not None and r["tpot_ms"] > cfg["tpot_slo_ms"]
    ]
    warns = [
        r["request_id"] for r in rows if r["kv_pressure_pct"] >= cfg["pressure_warn_pct"]
    ]
    degraded = prefix_degraded(prefix_buckets(rows))
    if ttft_viols or tpot_viols:
        verdict = "VIOLATED"
    elif warns or degraded:
        verdict = "DEGRADED"
    else:
        verdict = "OK"
    return {
        "verdict": verdict,
        "ttft_violations": ttft_viols,
        "tpot_violations": tpot_viols,
        "pressure_warnings": warns,
    }


def build(fixture: Path) -> Tuple[str, str]:
    raw = fixture.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    text = raw.decode("utf-8")
    parsed_rows, zoo, blanks = parse_trace_text(text)

    rows: List[Dict[str, Any]] = []
    for r in parsed_rows:
        rows.append(
            {
                "request_id": r["request_id"],
                "host": r["host"],
                "model": r["model"],
                "prompt_tokens": r["prompt_tokens"],
                "output_tokens": r["output_tokens"],
                "cached_tokens": r["cached_tokens"],
                "ttft_ms": r["ttft_ms"],
                "latency_ms": r["latency_ms"],
                "tpot_ms": tpot_ms(r),
                "prefix_hit_rate": prefix_hit_rate(r),
                "kv_pressure_pct": kv_pressure_pct(r),
            }
        )

    buckets = prefix_buckets(parsed_rows)
    degraded = prefix_degraded(buckets)
    default_v = verdict_of(rows, SLO_DEFAULTS)

    ttfts = [r["ttft_ms"] for r in rows]
    tpots = [r["tpot_ms"] for r in rows if r["tpot_ms"] is not None]
    hits = [r["prefix_hit_rate"] for r in rows]
    ttft_summary = summarize(ttfts)
    tpot_summary = summarize(tpots)

    payload: Dict[str, Any] = {
        "schema": SCHEMA,
        "provenance": {
            "fixture": str(fixture.relative_to(ROOT.parent)) if fixture.is_relative_to(ROOT.parent) else str(fixture),
            "fixture_sha256": sha,
            "tool": "kv-slo-bench (l3-portfolio/oss-tools/kv-slo-bench)",
            "laws": "metrics.py tpot/prefix-hit/kv-pressure + report.py verdict law",
        },
        "slo_defaults": dict(SLO_DEFAULTS),
        "rows": rows,
        "zoo": zoo,
        "blank_lines": blanks,
        "buckets": buckets,
        "prefix_degraded": degraded,
        "summary": {
            "n": len(rows),
            "verdict_default": default_v["verdict"],
            "ttft_violations_default": default_v["ttft_violations"],
            "tpot_violations_default": default_v["tpot_violations"],
            "pressure_warnings_default": default_v["pressure_warnings"],
            "ttft_summary": ttft_summary,
            "tpot_summary": tpot_summary,
            "prefix_hit_mean": round(sum(hits) / len(hits), 4) if hits else None,
        },
    }
    rel = OUT.relative_to(ROOT)
    js = (
        "// GENERATED by scripts/build_kv_slo_cliff_data.py - do not edit by hand.\n"
        "// Schema: %s | provenance sha256 pinned to %s\n"
        "window.KVSloCliffData = %s;\n" % (SCHEMA, payload["provenance"]["fixture"], json.dumps(payload, separators=(",", ":")))
    )
    del rel
    return js, sha


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify OUT is current; write nothing")
    ap.add_argument("--fixture", default=str(DEFAULT_FIXTURE), help="trace JSONL path override")
    args = ap.parse_args()

    fixture = Path(args.fixture)
    if not fixture.exists():
        print(f"MISSING fixture {fixture}", file=sys.stderr)
        return 2
    js, sha = build(fixture)
    if args.check:
        cur = OUT.read_text() if OUT.exists() else ""
        if cur == js:
            print(f"OK kv-slo-cliff-data.js in sync (sha256 {sha[:16]})")
            return 0
        print("STALE kv-slo-cliff-data.js - rerun scripts/build_kv_slo_cliff_data.py", file=sys.stderr)
        return 1
    OUT.write_text(js)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(js)} bytes, provenance sha256 {sha[:16]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())