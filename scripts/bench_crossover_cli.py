#!/usr/bin/env python3
"""Bisection solver for the input-fraction break-even crossover of two
model pricing curves.

Input: JSON spec ``{"models": [{"name", "input_usd_per_1m",
"output_usd_per_1m"}, ...]}`` with exactly two models (``--input -``
reads stdin). Blended cost at input fraction f (share of tokens that
are input): ``blended(f) = f*input_rate + (1-f)*output_rate``.
``diff(f) = blended_a(f) - blended_b(f)`` is linear in f.

Laws: if diff(0) == 0 or diff(1) == 0 the crossover is that endpoint
(``iterations`` 0). If diff(0) and diff(1) share a sign there is no
crossover in [0, 1] (``crossover`` null, ``cheaper_always`` set).
Otherwise bisect [0, 1] until ``hi - lo <= --tolerance`` (default
1e-9) or ``--iterations`` (default 60) exhausted; crossover is the
midpoint. ``cheaper_below`` / ``cheaper_above`` name the cheaper
model for f below / above the crossover. Exit 0 ok, 2 usage /
unreadable / bad spec. ``--demo`` = deterministic fixture whose
analytic crossover is 0.4. Stdlib only, offline, clockless.
Schema ``continuous/bench-crossover/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/bench-crossover/v1"
_DEMO = {"models": [
    {"name": "glimmer-1.5", "input_usd_per_1m": 0.50, "output_usd_per_1m": 2.00},
    {"name": "api-frontier", "input_usd_per_1m": 2.00, "output_usd_per_1m": 1.00},
]}


def _rate(model: dict, key: str, name: str) -> float:
    value = model.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value) or value < 0:
        raise ValueError(f"model {name!r}: {key} must be finite >= 0, got {value!r}")
    return float(value)


def _validate(spec: object) -> list[dict]:
    if not isinstance(spec, dict) or not isinstance(spec.get("models"), list):
        raise ValueError("spec must be an object with a 'models' list")
    raw = spec["models"]
    if len(raw) != 2:
        raise ValueError(f"exactly 2 models required, got {len(raw)}")
    models = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("each model must be an object")
        name = entry.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError("each model needs a non-empty string name")
        inp = _rate(entry, "input_usd_per_1m", name)
        out = _rate(entry, "output_usd_per_1m", name)
        if inp == 0 and out == 0:
            raise ValueError(f"model {name!r}: at least one rate must be > 0")
        models.append({"name": name, "input_usd_per_1m": inp,
                       "output_usd_per_1m": out})
    if models[0]["name"] == models[1]["name"]:
        raise ValueError("model names must be distinct")
    return models


def _blended(model: dict, fraction: float) -> float:
    return fraction * model["input_usd_per_1m"] \
        + (1.0 - fraction) * model["output_usd_per_1m"]


def analyze(spec: object, tolerance: float = 1e-9, iterations: int = 60) -> dict:
    models = _validate(spec)
    if not 0.0 < tolerance <= 1.0:
        raise ValueError(f"tolerance must be in (0, 1], got {tolerance}")
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations < 1:
        raise ValueError(f"iterations must be an int >= 1, got {iterations}")
    a, b = models
    diff = lambda f: _blended(a, f) - _blended(b, f)  # noqa: E731
    d0, d1 = diff(0.0), diff(1.0)
    base = {"schema": SCHEMA, "model_a": a["name"], "model_b": b["name"],
            "diff_at_0": d0, "diff_at_1": d1}
    if d0 == 0.0:
        return {**base, "crossover": 0.0, "iterations": 0, "residual": 0.0,
                "cheaper_below": None, "cheaper_above": b["name"] if d1 > 0 else a["name"],
                "cheaper_always": None}
    if d1 == 0.0:
        return {**base, "crossover": 1.0, "iterations": 0, "residual": 0.0,
                "cheaper_below": a["name"] if d0 < 0 else b["name"],
                "cheaper_above": None, "cheaper_always": None}
    if (d0 < 0) == (d1 < 0):
        return {**base, "crossover": None, "iterations": 0, "residual": None,
                "cheaper_below": None, "cheaper_above": None,
                "cheaper_always": a["name"] if d0 < 0 else b["name"]}
    lo, hi, used = 0.0, 1.0, 0
    while hi - lo > tolerance and used < iterations:
        mid = (lo + hi) / 2.0
        if (diff(mid) < 0) == (d0 < 0):
            lo = mid
        else:
            hi = mid
        used += 1
    crossover = (lo + hi) / 2.0
    return {**base, "crossover": crossover, "iterations": used,
            "residual": abs(diff(crossover)),
            "cheaper_below": a["name"] if d0 < 0 else b["name"],
            "cheaper_above": a["name"] if d1 < 0 else b["name"],
            "cheaper_always": None}


def load_spec(path: str) -> object:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        return json.load(handle)
    finally:
        if handle is not sys.stdin:
            handle.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Input-fraction break-even crossover (bisection)")
    parser.add_argument("--input", help="JSON spec file or - for stdin")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--tolerance", type=float, default=1e-9)
    parser.add_argument("--iterations", type=int, default=60)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = analyze(_DEMO if args.demo else load_spec(args.input),
                         args.tolerance, args.iterations)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"bench_crossover: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"{result['model_a']} vs {result['model_b']}: "
              f"crossover={result['crossover']} cheaper_always={result['cheaper_always']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
