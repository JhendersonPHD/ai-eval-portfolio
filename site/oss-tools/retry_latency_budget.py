#!/usr/bin/env python3
"""Retry-latency budget guard (MIT-licensed, ft7 Wave 402, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to mcp_recovery_scorer:
scores recorded MCP episodes and checks each tool's retry-attempt
p90 latency against a budget (default 2000 ms). Exit 0 = all tools
within budget, 1 = at least one over, 2 = bad input.

Input JSON: a list of episodes, or {"episodes": [...]}. Each episode:
    {"task_id": "t1", "tool": "search", "attempts": [
        {"ok": false, "latency_ms": 120},
        {"ok": true, "latency_ms": 2400}]}

Only retry attempts (index >= 1) with a numeric latency_ms feed the
per-tool p90 (nearest-rank). Tool-less episodes group as "unknown".
Output is zero-leak: task_ids never appear; only tool names, counts,
and latency numbers. Deterministic: no clock, no randomness.

Output contract: stdout carries ONLY tool names/counts/latencies;
validation/IO/usage errors go to stderr with exit 2.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

DEFAULT_BUDGET_MS = 2000.0

# A tool name is emitted verbatim as an output label, so it is validated as
# one: no control characters (a newline forges a whole output line), no
# leading/trailing whitespace, bounded length. Validated, not suppressed --
# tool names are contractual output pinned by the card's MIT proof gates.
_TOOL_MAX = 64


def _kind(v: object) -> str:
    """JSON type name of v.

    W598 zero-leak law: a validation error reports the TYPE of the offending
    field, never its value (CWE-209). Duplicated per file on purpose: this is
    a standalone single-file CLI a reader can copy out of the README.
    """
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "dict"
    return type(v).__name__


def _finite_float(v: object, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{name}: finite number required; got {_kind(v)}")
    try:
        f = float(v)
    except OverflowError:
        raise ValueError(
            f"{name}: finite number required; got {_kind(v)} beyond float64 range"
        ) from None
    if not math.isfinite(f):
        raise ValueError(f"{name}: finite number required; got non-finite {_kind(v)}")
    return f


def _validate_tool(tool: object, name: str) -> str:
    """Accept only a label safe to print as an output line.

    str.isprintable() rejects newline, tab and every other control character,
    which is what made output-line forgery possible. No `re`: the card's MIT
    proof gate whitelists this script's imports.
    """
    if not isinstance(tool, str) or not tool.strip():
        raise ValueError(f"{name}: non-empty string required")
    if len(tool) > _TOOL_MAX:
        raise ValueError(f"{name}: at most {_TOOL_MAX} characters required")
    if not tool.isprintable() or tool != tool.strip():
        raise ValueError(
            f"{name}: printable characters without surrounding whitespace required"
        )
    return tool


def _load_input(path: Path) -> object:
    """Parse a JSON input file without echoing its path or content (CWE-209)."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValueError("input file is not valid UTF-8 text") from None
    except OSError:
        raise ValueError("input file could not be read") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"input file is not valid JSON (line {exc.lineno}, column {exc.colno})"
        ) from None
    except RecursionError:
        raise ValueError("input JSON is nested too deeply") from None


class _ArgParser(argparse.ArgumentParser):
    """ArgumentParser whose errors never quote an argv token (CWE-209)."""

    def error(self, message: str):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: invalid command line (argument value withheld)",
              file=sys.stderr)
        raise SystemExit(2)


def _percentile(sorted_values: list, pct: float) -> float:
    rank = max(1, -(-int(pct) * len(sorted_values) // 100))
    return round(float(sorted_values[rank - 1]), 4)


def score_budgets(episodes: object, budget_ms: float = DEFAULT_BUDGET_MS,
                  percentile: int = 90) -> dict:
    if isinstance(percentile, bool) or not isinstance(percentile, int) or not 1 <= percentile <= 99:
        raise ValueError("percentile: integer within [1, 99] required")
    budget_ms = _finite_float(budget_ms, "budget_ms")
    if budget_ms <= 0:
        raise ValueError("budget_ms: positive finite number required")
    if not isinstance(episodes, list):
        raise ValueError("episodes: list required")
    by_tool: dict[str, list[float]] = {}
    for i, ep in enumerate(episodes):
        if not isinstance(ep, dict):
            raise ValueError(f"episodes[{i}]: not an object")
        tool = ep.get("tool")
        if tool is not None:
            tool = _validate_tool(tool, f"episodes[{i}].tool")
        attempts = ep.get("attempts")
        if not isinstance(attempts, list) or not attempts:
            raise ValueError(f"episodes[{i}].attempts: non-empty list required")
        for j, a in enumerate(attempts):
            if not isinstance(a, dict) or not isinstance(a.get("ok"), bool):
                raise ValueError(f"episodes[{i}].attempts[{j}]: {{'ok': bool}} required")
            lat = a.get("latency_ms")
            if lat is not None:
                lat = _finite_float(lat, f"episodes[{i}].attempts[{j}].latency_ms")
                if lat < 0:
                    raise ValueError(
                        f"episodes[{i}].attempts[{j}].latency_ms: "
                        "non-negative finite number required"
                    )
            if j >= 1 and lat is not None:
                by_tool.setdefault(tool or "unknown", []).append(lat)
    tools = {}
    for name in sorted(by_tool):
        vals = sorted(by_tool[name])
        p = _percentile(vals, percentile)
        entry = {"count": len(vals), f"p{percentile}_ms": p,
                 "over_budget": p > budget_ms}
        if percentile == 90:
            entry["p90_ms"] = p  # back-compat alias for the default
        tools[name] = entry
    return {"budget_ms": budget_ms, "percentile": percentile, "tools": tools,
            "retry_samples": sum(len(v) for v in by_tool.values()),
            "has_retry_samples": bool(by_tool),
            "all_within_budget": all(not t["over_budget"] for t in tools.values())}


def demo_episodes() -> list:
    return [
        {"task_id": "demo-1", "tool": "search", "attempts": [
            {"ok": False, "latency_ms": 100}, {"ok": True, "latency_ms": 300}]},
        {"task_id": "demo-2", "tool": "search", "attempts": [
            {"ok": False, "latency_ms": 100}, {"ok": True, "latency_ms": 500}]},
        {"task_id": "demo-3", "tool": "fetch", "attempts": [
            {"ok": False, "latency_ms": 100}, {"ok": True, "latency_ms": 4500}]},
    ]


def main(argv=None) -> int:
    ap = _ArgParser(description="Retry-latency budget guard")
    ap.add_argument("--input", type=Path, help="episodes JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo episodes")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--budget-ms", type=float, default=DEFAULT_BUDGET_MS)
    ap.add_argument("--percentile", type=int, default=90,
                    help="nearest-rank percentile to budget against (1-99)")
    args = ap.parse_args(argv)
    if args.demo and args.input:
        print("--demo and --input are mutually exclusive", file=sys.stderr)
        return 2
    try:
        if args.demo:
            episodes = demo_episodes()
        elif args.input:
            data = _load_input(args.input)
            episodes = data["episodes"] if isinstance(data, dict) else data
        else:
            ap.print_help(sys.stderr)
            return 2
        result = score_budgets(episodes, args.budget_ms, args.percentile)
    except (ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=1, sort_keys=True, allow_nan=False))
    else:
        for name, t in result["tools"].items():
            print(f"{name}: p{result['percentile']}={t[f'p{result['percentile']}_ms']}ms "
                  f"count={t['count']} "
                  f"{'OVER' if t['over_budget'] else 'ok'} (budget {result['budget_ms']}ms)")
        print("ALL WITHIN BUDGET" if result["all_within_budget"] else "OVER BUDGET")
    if not result["has_retry_samples"]:
        print("NO RETRY SAMPLES", file=sys.stderr)
        return 2
    return 0 if result["all_within_budget"] else 1


if __name__ == "__main__":
    sys.exit(main())
