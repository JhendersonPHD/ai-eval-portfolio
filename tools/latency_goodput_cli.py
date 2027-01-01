#!/usr/bin/env python3
"""SLA goodput ratio: fraction of requests meeting BOTH TTFT and TPOT ceilings.

Pure Python, stdlib only. Input is JSONL (or a JSON list / ``{"requests":
...}`` wrapper), one request per line::

    {"request_id": "r1", "ttft_ms": 120, "tpot_ms": 30}

TTFT aliases: ``ttft`` / ``ttft_ms`` / ``first_token_ms``; TPOT aliases:
``tpot`` / ``tpot_ms`` / ``token_ms`` (all numbers >= 0). A request missing
either field is counted in ``n_missing`` and excluded from the denominator
(never silently treated as a pass or a fail). A request is "good" when
``ttft <= --ttft-ceiling`` AND ``tpot <= --tpot-ceiling`` (defaults 200 ms
and 50 ms; ceilings must be > 0).

Reports ``goodput_ratio`` plus the four-way pass breakdown (both / TTFT
only / TPOT only / neither), per-metric pass rates, and nearest-rank
p50/p95/p99 for each metric over scored requests. Schema
``l3-portfolio/latency-goodput/v1``. ``--out`` writes the JSON report
(stdout default). Exit 0 ok, 2 bad input.
"""
import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/latency-goodput/v1"
_TTFT_KEYS = ("ttft", "ttft_ms", "first_token_ms")
_TPOT_KEYS = ("tpot", "tpot_ms", "token_ms")


def _pick_number(obj, keys):
    for key in keys:
        value = obj.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
            return float(value)
    return None


def parse_requests(data):
    """Normalize JSONL text or parsed JSON into [(ttft, tpot)] (None if missing)."""
    if isinstance(data, str):
        items = []
        for lineno, line in enumerate(data.splitlines(), 1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
    elif isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("requests"), list):
        items = data["requests"]
    else:
        raise ValueError("expected JSONL, a list, or {\"requests\": [...]}")
    requests = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"request {index}: expected an object")
        requests.append((_pick_number(item, _TTFT_KEYS), _pick_number(item, _TPOT_KEYS)))
    if not requests:
        raise ValueError("need at least 1 request")
    return requests


def _percentile(sorted_values, q):
    """Nearest-rank percentile: sorted[ceil(q * n) - 1]."""
    if not sorted_values:
        return None
    return sorted_values[max(0, min(len(sorted_values) - 1, math.ceil(q * len(sorted_values)) - 1))]


def build_report(requests, ttft_ceiling=200.0, tpot_ceiling=50.0):
    scored = [(ttft, tpot) for ttft, tpot in requests if ttft is not None and tpot is not None]
    counts = {"both": 0, "ttft_only": 0, "tpot_only": 0, "neither": 0}
    for ttft, tpot in scored:
        ok_ttft, ok_tpot = ttft <= ttft_ceiling, tpot <= tpot_ceiling
        counts[("both" if ok_ttft and ok_tpot else "ttft_only" if ok_ttft
                else "tpot_only" if ok_tpot else "neither")] += 1
    n = len(scored)
    ttfts = sorted(ttft for ttft, _ in scored)
    tpots = sorted(tpot for _, tpot in scored)
    return {
        "schema": SCHEMA, "ttft_ceiling_ms": ttft_ceiling, "tpot_ceiling_ms": tpot_ceiling,
        "n_requests": len(requests), "n_scored": n,
        "n_missing": len(requests) - n, "n_good": counts["both"],
        "goodput_ratio": (counts["both"] / n) if n else None,
        "ttft_pass_rate": ((counts["both"] + counts["ttft_only"]) / n) if n else None,
        "tpot_pass_rate": ((counts["both"] + counts["tpot_only"]) / n) if n else None,
        "breakdown": counts,
        "ttft_percentiles_ms": {f"p{q}": _percentile(ttfts, q / 100)
                                for q in (50, 95, 99)},
        "tpot_percentiles_ms": {f"p{q}": _percentile(tpots, q / 100)
                                for q in (50, 95, 99)},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL or JSON file of per-request latencies")
    ap.add_argument("--ttft-ceiling", type=float, default=200.0)
    ap.add_argument("--tpot-ceiling", type=float, default=50.0)
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    if args.ttft_ceiling <= 0 or args.tpot_ceiling <= 0:
        print("latency_goodput_cli: ceilings must be > 0", file=sys.stderr)
        return 2
    try:
        text = Path(args.input).read_text(encoding="utf-8")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = text  # JSONL
        requests = parse_requests(data)
    except (OSError, ValueError) as exc:
        print(f"latency_goodput_cli: {exc}", file=sys.stderr)
        return 2
    report = build_report(requests, args.ttft_ceiling, args.tpot_ceiling)
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
