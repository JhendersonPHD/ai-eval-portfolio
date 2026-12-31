#!/usr/bin/env python3
"""Two-sample Kolmogorov-Smirnov score-drift CLI over JSONL distributions.

Input: one record per score, ``{"group": "baseline"|"current", "score": <number>}``
(``--group-field``/``--score-field`` override the keys; ``--baseline``/``--current``
override the group labels). Exactly two groups required. ``D`` is the supremum
absolute CDF difference over pooled values; ``p`` uses the asymptotic
Kolmogorov distribution with the standard ``sqrt(ne) + 0.12 + 0.11/sqrt(ne)``
correction. ``--max-d`` exits 2 iff D > threshold; ``--alpha`` exits 2 iff
p < alpha (significant drift). Schema ``continuous/ks-drift/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict

SCHEMA = "continuous/ks-drift/v1"


def load_jsonl(path: str, group_field: str, score_field: str) -> dict[str, list[float]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    groups: dict[str, list[float]] = defaultdict(list)
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict) or group_field not in obj or score_field not in obj:
                raise ValueError(f"line {lineno}: missing {group_field!r} or {score_field!r}")
            group = obj[group_field]
            if not isinstance(group, str) or not group.strip():
                raise ValueError(f"line {lineno}: group must be a non-empty string")
            score = obj[score_field]
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
                raise ValueError(f"line {lineno}: score must be a finite number")
            groups[group].append(float(score))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not groups:
        raise ValueError("no records found")
    return dict(groups)


def _kolmogorov_p(d: float, n1: int, n2: int) -> float:
    if d <= 0:
        return 1.0
    ne = n1 * n2 / (n1 + n2)
    lam = (math.sqrt(ne) + 0.12 + 0.11 / math.sqrt(ne)) * d
    total = sum(((-1) ** (k - 1)) * math.exp(-2 * k * k * lam * lam) for k in range(1, 101))
    return min(1.0, max(0.0, 2 * total))


def analyze(groups: dict[str, list[float]], baseline: str = "baseline", current: str = "current") -> dict:
    if set(groups) != {baseline, current}:
        raise ValueError(f"expected exactly groups {baseline!r} and {current!r}, got {sorted(groups)}")
    a, b = sorted(groups[baseline]), sorted(groups[current])
    if not a or not b:
        raise ValueError("each group needs at least one score")
    d, at = 0.0, None
    for value in sorted(set(a) | set(b)):
        diff = abs(sum(1 for x in a if x <= value) / len(a) - sum(1 for x in b if x <= value) / len(b))
        if diff > d:
            d, at = diff, value
    summary = {name: {"n": len(vals), "mean": sum(vals) / len(vals), "min": min(vals), "max": max(vals)}
               for name, vals in ((baseline, a), (current, b))}
    return {"schema": SCHEMA, "baseline": baseline, "current": current, "groups": summary,
            "d": d, "d_at": at, "p_value": _kolmogorov_p(d, len(a), len(b))}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Two-sample KS score-drift over JSONL groups")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--baseline", default="baseline")
    p.add_argument("--current", default="current")
    p.add_argument("--group-field", default="group")
    p.add_argument("--score-field", default="score")
    p.add_argument("--max-d", type=float, default=None, help="exit 2 iff D > threshold")
    p.add_argument("--alpha", type=float, default=None, help="exit 2 iff p < alpha")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input, args.group_field, args.score_field), args.baseline, args.current)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"D={result['d']:.4f} at={result['d_at']} p={result['p_value']:.4f} "
              f"baseline_n={result['groups'][args.baseline]['n']} current_n={result['groups'][args.current]['n']}")
    if args.max_d is not None and result["d"] > args.max_d:
        return 2
    if args.alpha is not None and result["p_value"] < args.alpha:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
