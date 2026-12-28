#!/usr/bin/env python3
"""Population Stability Index (PSI) feature-drift analyzer.

Baseline and current are JSONL files. Each record is either a
feature->number mapping (``{"age": 42, "score": 0.7}``) or a
single-feature row ``{"feature": "age", "value": 42}`` (``id`` ignored).
Features present in either file are scored; a feature missing from a
file contributes no values there (empty side -> error).

Bins are baseline quantiles (linear interpolation, unique edges only;
constant baseline collapses to one bin -> PSI 0.0). Zero proportions
are floored at ``--epsilon`` (default 1e-4) before renormalizing.
Per bin: ``(curr% - base%) * ln(curr% / base%)``; PSI is the sum.
Bands: <0.1 stable, <0.25 moderate, else significant.
Exit 2 iff any feature PSI >= ``--threshold`` (default 0.2).
Stdlib only, offline, clockless. Schema ``continuous/psi-drift/v1``.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import sys

SCHEMA = "continuous/psi-drift/v1"


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def load_features(path: str) -> dict[str, list[float]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        features: dict[str, list[float]] = {}
        for lineno, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path} line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"{path} line {lineno}: expected object")
            if "feature" in obj and "value" in obj:
                if not isinstance(obj["feature"], str) or not _is_number(obj["value"]):
                    raise ValueError(f"{path} line {lineno}: feature/value row malformed")
                features.setdefault(obj["feature"], []).append(float(obj["value"]))
                continue
            for key, val in obj.items():
                if key == "id":
                    continue
                if not _is_number(val):
                    raise ValueError(f"{path} line {lineno}: {key} must be a finite number, got {val!r}")
                features.setdefault(key, []).append(float(val))
        return features
    finally:
        if handle is not sys.stdin:
            handle.close()


def _quantile(sorted_vals: list[float], q: float) -> float:
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    frac = pos - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def quantile_edges(values: list[float], bins: int) -> list[float]:
    if bins < 2:
        raise ValueError("bins must be >= 2")
    if not values:
        raise ValueError("no values")
    ordered = sorted(values)
    edges = []
    for i in range(1, bins):
        edge = _quantile(ordered, i / bins)
        if not edges or edge > edges[-1]:
            edges.append(edge)
    return edges


def _proportions(values: list[float], edges: list[float]) -> list[float]:
    counts = [0] * (len(edges) + 1)
    for v in values:
        counts[bisect.bisect_right(edges, v)] += 1
    return [c / len(values) for c in counts]


def psi_proportions(base: list[float], curr: list[float], epsilon: float = 1e-4) -> float:
    if len(base) != len(curr) or not base:
        raise ValueError("proportion lists must be non-empty and equal length")
    def floor(props):
        floored = [max(p, epsilon) for p in props]
        total = sum(floored)
        return [p / total for p in floored]
    base, curr = floor(base), floor(curr)
    return sum((c - b) * math.log(c / b) for b, c in zip(base, curr))


def compute_psi(base_values: list[float], curr_values: list[float],
                bins: int = 10, epsilon: float = 1e-4) -> dict:
    if not base_values or not curr_values:
        raise ValueError("both sides need values")
    edges = quantile_edges(base_values, bins)
    psi = psi_proportions(_proportions(base_values, edges),
                          _proportions(curr_values, edges), epsilon)
    band = "stable" if psi < 0.1 else "moderate" if psi < 0.25 else "significant"
    return {"psi": psi, "band": band, "bins": len(edges) + 1,
            "n_baseline": len(base_values), "n_current": len(curr_values)}


def analyze(baseline: dict[str, list[float]], current: dict[str, list[float]],
            bins: int = 10, epsilon: float = 1e-4) -> dict:
    if not baseline or not current:
        raise ValueError("both files need at least one feature")
    if not 0.0 < epsilon < 0.5:
        raise ValueError("epsilon must be in (0, 0.5)")
    rows = []
    for name in sorted(set(baseline) | set(current)):
        if name not in baseline or name not in current:
            raise ValueError(f"feature {name!r} missing from one side")
        rows.append({"feature": name, **compute_psi(baseline[name], current[name], bins, epsilon)})
    return {"schema": SCHEMA, "bins_requested": bins, "epsilon": epsilon, "features": rows}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="PSI feature-drift over baseline/current JSONL")
    p.add_argument("--baseline", required=True, help="baseline JSONL path, or '-' for stdin")
    p.add_argument("--current", required=True, help="current JSONL path, or '-' for stdin")
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--epsilon", type=float, default=1e-4)
    p.add_argument("--threshold", type=float, default=0.2, help="exit 2 iff any PSI >= this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    if args.bins < 2 or not 0.0 <= args.threshold:
        print("--bins must be >= 2 and --threshold >= 0", file=sys.stderr)
        return 1
    try:
        result = analyze(load_features(args.baseline), load_features(args.current),
                         args.bins, args.epsilon)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for row in result["features"]:
            print(f"{row['feature']}: psi={row['psi']:.4f} band={row['band']} "
                  f"bins={row['bins']} n_baseline={row['n_baseline']} n_current={row['n_current']}")
    return 2 if any(r["psi"] >= args.threshold for r in result["features"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
