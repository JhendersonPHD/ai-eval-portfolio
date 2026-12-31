#!/usr/bin/env python3
"""MCP retry / schema-error recovery scorer (MIT-licensed, Wave 1025, L7 et6).

Standalone, stdlib-only, offline. Scores recorded MCP tool-call episodes
(one episode = one task, ordered attempts) and reports first-try success,
eventual success, recovery after a failed first attempt, schema-error
recovery, retry rate, and mean attempts — per error kind as well as overall.
Episodes may carry ``tool`` and attempts ``latency_ms``; retry attempts
(index >= 1) feed per-tool latency percentiles (nearest-rank p50/p90/p99,
plus count/mean/min/max) under ``per_tool_retry_latency`` (tool-less
episodes group as ``"unknown"``).

Input JSON: a list of episodes, or {"episodes": [...]}. Each episode:

    {"task_id": "t1", "attempts": [
        {"ok": false, "error_kind": "schema"},
        {"ok": true}]}

`error_kind` is required on failures, must be one of ERROR_KINDS, and is
ignored on successes. Only the first `max_attempts` attempts count
(default 3); later attempts are truncated, not an error. Empty attempt
lists, non-dict attempts, and unknown error kinds raise ValueError.

Rates are rounded to 4 decimals; empty input scores all-zero rates with
total 0 (no division by zero). Deterministic: no clock, no randomness.
Input is parsed with strict JSON: the non-standard literals ``NaN``,
``Infinity`` and ``-Infinity`` are rejected, and ``latency_ms`` must be a
finite non-negative number (guards against a lone NaN poisoning every
percentile and against OverflowError on arbitrary-precision ints).

Output contract: stdout carries ONLY aggregate metrics (no ``task_id``,
no input paths); validation/IO errors go to stderr with exit 2.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ERROR_KINDS = ("schema", "unknown_tool", "missing_arg", "type_mismatch",
               "timeout", "server", "other")


def _rate(num: int, den: int) -> float:
    return round(num / den, 4) if den else 0.0


def _validate(episode: object, index: int) -> list[dict]:
    if not isinstance(episode, dict):
        raise ValueError(f"episodes[{index}]: not an object")
    tool = episode.get("tool")
    if tool is not None and (not isinstance(tool, str) or not tool.strip()):
        raise ValueError(f"episodes[{index}].tool: non-empty string required")
    attempts = episode.get("attempts")
    if not isinstance(attempts, list) or not attempts:
        raise ValueError(f"episodes[{index}].attempts: non-empty list required")
    for j, a in enumerate(attempts):
        if not isinstance(a, dict) or not isinstance(a.get("ok"), bool):
            raise ValueError(f"episodes[{index}].attempts[{j}]: {{'ok': bool}} required")
        if not a["ok"]:
            kind = a.get("error_kind")
            if kind not in ERROR_KINDS:
                raise ValueError(
                    f"episodes[{index}].attempts[{j}].error_kind: one of {list(ERROR_KINDS)}")
        lat = a.get("latency_ms")
        if lat is not None:
            if isinstance(lat, bool) or not isinstance(lat, (int, float)):
                raise ValueError(f"episodes[{index}].attempts[{j}].latency_ms: number required")
            try:
                lat_f = float(lat)
            except OverflowError:
                lat_f = math.inf
            if not math.isfinite(lat_f) or lat_f < 0:
                raise ValueError(
                    f"episodes[{index}].attempts[{j}].latency_ms: finite non-negative number required")
    return attempts


def _percentile(sorted_values: list, pct: float) -> float:
    """Nearest-rank percentile: value at ceil(pct/100 * n) (1-based)."""
    rank = max(1, -(-int(pct) * len(sorted_values) // 100))  # ceil(pct*n/100)
    return round(float(sorted_values[rank - 1]), 4)


def _latency_summary(values: list) -> dict:
    if not values:
        return {"count": 0, "mean": 0.0, "min": 0.0, "max": 0.0,
                "p50": 0.0, "p90": 0.0, "p99": 0.0}
    vals = sorted(values)
    return {
        "count": len(vals),
        "mean": _mean(vals),
        "min": round(float(vals[0]), 4),
        "max": round(float(vals[-1]), 4),
        "p50": _percentile(vals, 50),
        "p90": _percentile(vals, 90),
        "p99": _percentile(vals, 99),
    }


def _mean(vals: list) -> float:
    """Finite mean; sum overflow (1e308-scale latencies) is bad input (rc 2)."""
    mean = sum(vals) / len(vals)
    if not math.isfinite(mean):
        raise ValueError("latency values too large: mean overflowed to non-finite")
    return round(mean, 4)


def score_episodes(episodes: object, max_attempts: int = 3) -> dict:
    """Score episodes; see module docstring for input shape and rules."""
    if not isinstance(episodes, list):
        raise ValueError("episodes must be a list")
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
        raise ValueError("max_attempts must be an int >= 1")
    first_try = eventual = recovered = retried = 0
    schema_first = schema_recovered = 0
    attempts_total = 0
    per_kind: dict[str, dict] = {}
    per_tool_latency: dict[str, list] = {}
    for i, ep in enumerate(episodes):
        attempts = _validate(ep, i)[:max_attempts]
        attempts_total += len(attempts)
        for a in attempts[1:]:
            if a.get("latency_ms") is not None:
                per_tool_latency.setdefault(ep.get("tool") or "unknown", []).append(a["latency_ms"])
        first_ok = attempts[0]["ok"]
        eventual_ok = any(a["ok"] for a in attempts)
        first_try += first_ok
        eventual += eventual_ok
        if len(attempts) > 1:
            retried += 1
        if not first_ok and eventual_ok:
            recovered += 1
        if not first_ok:
            kind = attempts[0]["error_kind"]
            bucket = per_kind.setdefault(kind, {"count": 0, "recovered": 0})
            bucket["count"] += 1
            if eventual_ok:
                bucket["recovered"] += 1
                if kind == "schema":
                    schema_recovered += 1
            if kind == "schema":
                schema_first += 1
    failed_first = len(episodes) - first_try
    return {
        "total": len(episodes),
        "max_attempts": max_attempts,
        "first_try_success": first_try,
        "first_try_success_rate": _rate(first_try, len(episodes)),
        "eventual_success": eventual,
        "eventual_success_rate": _rate(eventual, len(episodes)),
        "recovered": recovered,
        "recovery_rate": _rate(recovered, failed_first),
        "schema_first_errors": schema_first,
        "schema_recovered": schema_recovered,
        "schema_recovery_rate": _rate(schema_recovered, schema_first),
        "retried": retried,
        "retry_rate": _rate(retried, len(episodes)),
        "mean_attempts": _rate(attempts_total, len(episodes)),
        "per_error_kind": {
            k: {"count": v["count"], "recovered": v["recovered"],
                "recovery_rate": _rate(v["recovered"], v["count"])}
            for k, v in sorted(per_kind.items())
        },
        "per_tool_retry_latency": {
            k: _latency_summary(v) for k, v in sorted(per_tool_latency.items())
        },
    }


def load_episodes(data: object) -> list:
    if isinstance(data, dict):
        if isinstance(data.get("episodes"), list):
            return data["episodes"]
        raise ValueError("top-level object needs an 'episodes' list")
    if isinstance(data, list):
        return data
    raise ValueError("input must be a list or {'episodes': [...]}")


DEMO_EPISODES = [
    {"task_id": "demo-1", "attempts": [{"ok": True}]},
    {"task_id": "demo-2", "attempts": [{"ok": False, "error_kind": "schema"}, {"ok": True}]},
    {"task_id": "demo-3", "attempts": [{"ok": False, "error_kind": "schema"},
                                       {"ok": False, "error_kind": "schema"}, {"ok": True}]},
    {"task_id": "demo-4", "attempts": [{"ok": False, "error_kind": "timeout"}, {"ok": True}]},
    {"task_id": "demo-5", "attempts": [{"ok": False, "error_kind": "unknown_tool"},
                                       {"ok": False, "error_kind": "unknown_tool"}]},
]


def _reject_constant(name: str) -> float:
    """json.loads(parse_constant=...) hook: RFC 8259 has no NaN/Infinity."""
    raise ValueError(f"{name} is not valid strict JSON input")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, help="episodes JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo episodes")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--max-attempts", type=int, default=3)
    args = ap.parse_args(argv)
    if args.demo == bool(args.input):
        ap.error("exactly one of --input or --demo required")
    try:
        raw = args.input.read_text() if args.input else None
        episodes = DEMO_EPISODES if args.demo else load_episodes(
            json.loads(raw, parse_constant=_reject_constant))
        result = score_episodes(episodes, max_attempts=args.max_attempts)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"mcp_recovery_scorer: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps(result, indent=2, allow_nan=False)
        print(payload)
    else:
        print(f"episodes={result['total']} first_try={result['first_try_success_rate']} "
              f"eventual={result['eventual_success_rate']} recovery={result['recovery_rate']} "
              f"schema_recovery={result['schema_recovery_rate']} retry={result['retry_rate']} "
              f"mean_attempts={result['mean_attempts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
