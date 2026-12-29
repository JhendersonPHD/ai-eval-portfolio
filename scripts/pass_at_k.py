#!/usr/bin/env python3
"""Unbiased pass@k code-eval estimator over JSONL trial counts.

Each line is one problem: ``{"n": <total trials>, "c": <correct trials>}``
(aliases ``total``/``trials`` for n and ``correct``/``passed``/``num_correct``
for c; ``--n-field``/``--c-field`` override). For each requested k the
unbiased estimator (Chen et al., HumanEval) is ``1 - C(n-c, k) / C(n, k)``,
computed with exact integer binomials; ``C(a, k) = 0`` when ``k > a`` so
``c >= 1`` and ``k > n - c`` gives exactly 1. Requires ``1 <= k <= n``.
Output aggregates the mean over problems per k. ``--min-pass-at-k`` exits 2
iff any requested k's mean falls below the threshold. Schema
``continuous/pass-at-k/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/pass-at-k/v1"
_N_KEYS = ("n", "total", "trials")
_C_KEYS = ("c", "correct", "passed", "num_correct")


def _pick(obj: dict, field: str, aliases: tuple[str, ...], lineno: int) -> int:
    for key in (field, *aliases):
        if key in obj:
            value = obj[key]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"line {lineno}: {key} must be a non-negative integer")
            return value
    raise ValueError(f"line {lineno}: missing {field!r} (or {aliases})")


def load_jsonl(path: str, n_field: str, c_field: str) -> list[tuple[int, int]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows: list[tuple[int, int]] = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: record must be an object")
            n = _pick(obj, n_field, _N_KEYS, lineno)
            c = _pick(obj, c_field, _C_KEYS, lineno)
            if n < 1:
                raise ValueError(f"line {lineno}: n must be >= 1")
            if c > n:
                raise ValueError(f"line {lineno}: c ({c}) must be <= n ({n})")
            rows.append((n, c))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not rows:
        raise ValueError("no records found")
    return rows


def _binom(a: int, k: int) -> int:
    return 0 if k > a else math.comb(a, k)


def pass_at_k(n: int, c: int, k: int) -> float:
    if not 1 <= k <= n:
        raise ValueError(f"k ({k}) must satisfy 1 <= k <= n ({n})")
    return 1.0 - _binom(n - c, k) / _binom(n, k)


def analyze(rows: list[tuple[int, int]], ks: list[int]) -> dict:
    if not rows:
        raise ValueError("no records found")
    if not ks or any(not isinstance(k, int) or k < 1 for k in ks):
        raise ValueError("ks must be a non-empty list of positive integers")
    for n, _ in rows:
        if max(ks) > n:
            raise ValueError(f"max k ({max(ks)}) exceeds n ({n}) for some problem")
    per_problem = [{"n": n, "c": c, "pass_at_k": {str(k): pass_at_k(n, c, k) for k in ks}}
                   for n, c in rows]
    means = {str(k): sum(p["pass_at_k"][str(k)] for p in per_problem) / len(per_problem)
             for k in ks}
    return {"schema": SCHEMA, "problems": len(rows), "ks": ks,
            "mean_pass_at_k": means, "per_problem": per_problem}


def _parse_ks(text: str) -> list[int]:
    try:
        ks = sorted({int(part) for part in text.split(",") if part.strip()})
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"bad --ks {text!r}") from exc
    if not ks or any(k < 1 for k in ks):
        raise argparse.ArgumentTypeError("--ks must be positive integers")
    return ks


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Unbiased pass@k estimator over JSONL trial counts")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--n-field", default="n")
    p.add_argument("--c-field", default="c")
    p.add_argument("--ks", type=_parse_ks, default=[1], help="comma-separated k values (default: 1)")
    p.add_argument("--min-pass-at-k", type=float, default=None,
                   help="exit 2 iff any requested k's mean < threshold")
    args = p.parse_args(argv)
    if args.min_pass_at_k is not None and not 0.0 <= args.min_pass_at_k <= 1.0:
        print("error: --min-pass-at-k must be between 0 and 1", file=sys.stderr)
        return 1
    try:
        result = analyze(load_jsonl(args.input, args.n_field, args.c_field), args.ks)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        detail = " ".join(f"pass@{k}={v:.4f}" for k, v in result["mean_pass_at_k"].items())
        print(f"{detail} problems={result['problems']}")
    if args.min_pass_at_k is not None and any(v < args.min_pass_at_k for v in result["mean_pass_at_k"].values()):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
