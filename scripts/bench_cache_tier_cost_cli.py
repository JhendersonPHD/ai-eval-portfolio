#!/usr/bin/env python3
"""Blended LLM cost estimator with cached vs uncached input tiers.

Input: JSON spec ``{"models": [{"name", "input_usd_per_1m",
"cached_input_usd_per_1m", "output_usd_per_1m"}], "workload":
{"input_tokens": int >= 0, "output_tokens": int >= 0,
"cached_fraction": 0..1}}``. ``cached_input_usd_per_1m`` aliases:
``cached_usd_per_1m`` / ``cache_usd_per_1m``. ``--cached-fraction``
overrides the workload fraction. ``--input -`` reads stdin.

Laws: cost = input_tokens * ((1-f)*input_rate + f*cached_rate)/1e6
+ output_tokens * output_rate/1e6. Cached rate must be <= input
rate. Per model: cost, blended input $/1M, savings_pct vs f=0
(0.0 when f=0 or no-cache cost is 0). Sweep over ``--fractions``
(default 0,0.25,0.5,0.75,1.0): per-fraction per-model costs +
cheapest model. Exit 0 ok, 2 usage/unreadable/bad spec.
``--demo`` = deterministic synthetic 2-model fixture.
Stdlib only, offline, clockless. Schema
``continuous/bench-cache-tier-cost/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/bench-cache-tier-cost/v1"
_CACHE_KEYS = ("cached_input_usd_per_1m", "cached_usd_per_1m", "cache_usd_per_1m")
_DEMO = {
    "models": [
        {"name": "glimmer-1.5", "input_usd_per_1m": 0.50,
         "cached_input_usd_per_1m": 0.05, "output_usd_per_1m": 1.50},
        {"name": "api-frontier", "input_usd_per_1m": 5.00,
         "cached_input_usd_per_1m": 0.50, "output_usd_per_1m": 25.00},
    ],
    "workload": {"input_tokens": 1_000_000, "output_tokens": 200_000,
                 "cached_fraction": 0.5},
}


def _rate(model: dict, keys: tuple[str, ...], name: str) -> float:
    for key in keys:
        if key in model:
            value = model[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not math.isfinite(value) or value < 0:
                raise ValueError(f"model {name!r}: {key} must be finite >= 0, got {value!r}")
            return float(value)
    raise ValueError(f"model {name!r}: missing one of {keys}")


def _validate(spec: object) -> tuple[list[dict], dict]:
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object")
    models_raw = spec.get("models")
    if not isinstance(models_raw, list) or not models_raw:
        raise ValueError("spec.models must be a non-empty list")
    models = []
    seen = set()
    for entry in models_raw:
        if not isinstance(entry, dict):
            raise ValueError("each model must be an object")
        name = entry.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError("each model needs a non-empty string name")
        if name in seen:
            raise ValueError(f"duplicate model name {name!r}")
        seen.add(name)
        inp = _rate(entry, ("input_usd_per_1m",), name)
        cached = _rate(entry, _CACHE_KEYS, name)
        out = _rate(entry, ("output_usd_per_1m",), name)
        if cached > inp:
            raise ValueError(f"model {name!r}: cached rate {cached} > input rate {inp}")
        models.append({"name": name, "input_usd_per_1m": inp,
                       "cached_input_usd_per_1m": cached,
                       "output_usd_per_1m": out})
    workload = spec.get("workload")
    if not isinstance(workload, dict):
        raise ValueError("spec.workload must be an object")
    tokens = {}
    for key in ("input_tokens", "output_tokens"):
        value = workload.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"workload.{key} must be an int >= 0, got {value!r}")
        tokens[key] = value
    if tokens["input_tokens"] == 0 and tokens["output_tokens"] == 0:
        raise ValueError("workload must have at least one token type > 0")
    frac = workload.get("cached_fraction", 0.0)
    if isinstance(frac, bool) or not isinstance(frac, (int, float)) \
            or not math.isfinite(frac) or not 0.0 <= frac <= 1.0:
        raise ValueError(f"workload.cached_fraction must be in [0, 1], got {frac!r}")
    return models, {**tokens, "cached_fraction": float(frac)}


def _cost(model: dict, workload: dict, fraction: float) -> dict:
    blended_input = (1.0 - fraction) * model["input_usd_per_1m"] \
        + fraction * model["cached_input_usd_per_1m"]
    cost = workload["input_tokens"] * blended_input / 1e6 \
        + workload["output_tokens"] * model["output_usd_per_1m"] / 1e6
    return {"name": model["name"], "cached_fraction": fraction,
            "blended_input_usd_per_1m": blended_input, "cost_usd": cost}


def analyze(spec: object, fraction_override: float | None = None,
            fractions: tuple[float, ...] | None = None) -> dict:
    models, workload = _validate(spec)
    if fraction_override is not None:
        if not 0.0 <= fraction_override <= 1.0:
            raise ValueError(f"--cached-fraction must be in [0, 1], got {fraction_override}")
        workload = {**workload, "cached_fraction": float(fraction_override)}
    fractions = fractions or (0.0, 0.25, 0.5, 0.75, 1.0)
    if not fractions or any(not 0.0 <= f <= 1.0 for f in fractions):
        raise ValueError("fractions must be non-empty with all values in [0, 1]")
    fraction = workload["cached_fraction"]
    rows = []
    for model in models:
        row = _cost(model, workload, fraction)
        base = _cost(model, workload, 0.0)["cost_usd"]
        row["savings_pct"] = (base - row["cost_usd"]) / base * 100.0 if base else 0.0
        rows.append(row)
    sweep = []
    for f in fractions:
        entries = [_cost(m, workload, f) for m in models]
        sweep.append({"cached_fraction": f, "models": entries,
                      "cheapest": min(entries, key=lambda e: (e["cost_usd"], e["name"]))["name"]})
    return {"schema": SCHEMA, "workload": workload, "models": rows,
            "cheapest": min(rows, key=lambda r: (r["cost_usd"], r["name"]))["name"],
            "sweep": sweep}


def load_spec(path: str) -> object:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        return json.load(handle)
    finally:
        if handle is not sys.stdin:
            handle.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Cached vs uncached input-tier cost estimator")
    parser.add_argument("--input", help="JSON spec file or - for stdin")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--cached-fraction", type=float, default=None)
    parser.add_argument("--fractions", default="0,0.25,0.5,0.75,1.0",
                        help="comma-separated sweep fractions in [0, 1]")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        fractions = tuple(float(x) for x in args.fractions.split(",") if x.strip())
        result = analyze(_DEMO if args.demo else load_spec(args.input),
                         args.cached_fraction, fractions)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"bench_cache_tier_cost: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for row in result["models"]:
            print(f"{row['name']}: cost=${row['cost_usd']:.4f} "
                  f"blended_input=${row['blended_input_usd_per_1m']:.4f}/1M "
                  f"savings={row['savings_pct']:.2f}%")
        print(f"cheapest={result['cheapest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
