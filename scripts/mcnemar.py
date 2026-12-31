#!/usr/bin/env python3
"""Exact McNemar test for two paired binary classifiers (JSONL).

Input: one record per item, ``{"a_correct": bool, "b_correct": bool}``
(0/1 accepted). ``--input -`` reads stdin. Only discordant pairs
(a-only, b-only) drive the test: with n = n10 + n01 and
k = min(n10, n01), the exact two-sided p-value is
``2 * sum_{i=0..k} C(n, i) / 2**n``, capped at 1.0 (n == 0 -> p = 1.0).
Also reports the continuity-corrected chi-square statistic
``(|n10 - n01| - 1)**2 / (n10 + n01)`` and both accuracies.
``significant`` means p < --alpha (default 0.05); exit 2 iff significant.

Stdlib only, offline, clockless. Schema ``continuous/mcnemar/v1``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/mcnemar/v1"


def _flag(obj: dict, key: str, lineno: int) -> int:
    v = obj.get(key)
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int) and v in (0, 1):
        return v
    raise ValueError(f"line {lineno}: {key} must be true/false or 0/1, got {v!r}")


def load_jsonl(path: str) -> list[tuple[int, int]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        pairs = []
        for lineno, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict) or "a_correct" not in obj or "b_correct" not in obj:
                raise ValueError(f"line {lineno}: need {{'a_correct', 'b_correct'}}")
            pairs.append((_flag(obj, "a_correct", lineno), _flag(obj, "b_correct", lineno)))
    finally:
        if path != "-":
            handle.close()
    if not pairs:
        raise ValueError("no records")
    return pairs


def analyze(pairs: list[tuple[int, int]], alpha: float = 0.05) -> dict:
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be in (0, 1)")
    if not pairs:
        raise ValueError("no records")
    n11 = sum(1 for a, b in pairs if a and b)
    n10 = sum(1 for a, b in pairs if a and not b)
    n01 = sum(1 for a, b in pairs if b and not a)
    n00 = len(pairs) - n11 - n10 - n01
    n = n10 + n01
    if n == 0:
        p_value, statistic = 1.0, 0.0
    else:
        p_value = min(1.0, 2.0 * sum(math.comb(n, i) for i in range(min(n10, n01) + 1)) / 2 ** n)
        statistic = (abs(n10 - n01) - 1) ** 2 / n
    return {"n": len(pairs), "both_correct": n11, "a_only": n10, "b_only": n01,
            "neither_correct": n00, "discordant": n,
            "accuracy_a": (n11 + n10) / len(pairs),
            "accuracy_b": (n11 + n01) / len(pairs),
            "chi2_continuity_corrected": statistic, "p_value": p_value,
            "alpha": alpha, "significant": p_value < alpha}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Exact McNemar test over paired binary JSONL")
    p.add_argument("--input", required=True, help="JSONL: {a_correct, b_correct} (or - for stdin)")
    p.add_argument("--alpha", type=float, default=0.05, help="significance level (default 0.05)")
    p.add_argument("--json", action="store_true", help="emit JSON payload")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input), args.alpha)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"schema": SCHEMA, **result}, indent=2, sort_keys=True))
    else:
        print(f"n: {result['n']}  both={result['both_correct']} a_only={result['a_only']} "
              f"b_only={result['b_only']} neither={result['neither_correct']}")
        print(f"accuracy_a: {result['accuracy_a']:.4f}  accuracy_b: {result['accuracy_b']:.4f}")
        print(f"chi2: {result['chi2_continuity_corrected']:.4f}  p: {result['p_value']:.6f} "
              f"(alpha {result['alpha']})  significant: {result['significant']}")
    return 2 if result["significant"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
