#!/usr/bin/env python3
"""Fisher exact test gate (MIT-licensed, ft7 Wave 436, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to mcnemar_gate: compares
two binary outcomes in a 2x2 table with fixed margins, exact (no
chi-square approximation). Exit 0 = significant at alpha, 1 = not
significant, 2 = bad input.

Table (a, b, c, d): row 1 = a, b; row 2 = c, d. With margins fixed,
the top-left cell a is hypergeometric:
    P(a) = C(r1, a) * C(r2, c) / C(n, col1)
Two-sided p = sum of P(a') over all tables with the same margins
whose probability is <= P(observed). Default alpha 0.05. A
significant result means the rows differ in their binary rate; it
does not say which row is better (read a/(a+b) vs c/(c+d)).

Input JSON: {"a": int >= 0, "b": int >= 0, "c": int >= 0,
"d": int >= 0} (extra keys ignored, never echoed) or a bare list
[a, b, c, d]. Output is zero-leak: only a, b, c, d, odds_ratio,
p, alpha, verdict. Deterministic: no clock, no randomness.
--json uses allow_nan=False.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_ALPHA = 0.05

# Counts are combined, so an integer beyond float64 range overflows
# the division. Reject above 2**53, the largest integer float64
# represents exactly, instead of crashing with OverflowError.
_INT_MAX = 2 ** 53


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _kind(v: object) -> str:
    """JSON type name of v.

    W598 zero-leak law: a validation error reports the TYPE of the
    offending field, never its value (CWE-209). Duplicated per file
    on purpose: this is a standalone single-file CLI a reader can
    copy out of the README.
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
        raise ValueError(f"{name} must be a finite number; got {_kind(v)}")
    try:
        f = float(v)
    except OverflowError:
        raise ValueError(
            f"{name} must be a finite number; got {_kind(v)} beyond float64 range"
        ) from None
    if not math.isfinite(f):
        raise ValueError(f"{name} must be a finite number; got non-finite {_kind(v)}")
    return f


def _count(v: object, name: str) -> int:
    if not _is_int(v) or v < 0:
        raise ValueError(f"{name} must be an integer >= 0; got {_kind(v)}")
    if v > _INT_MAX:
        raise ValueError(
            f"{name} must be an integer >= 0; got {_kind(v)} beyond {_INT_MAX}"
        )
    return v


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


def _table_prob(a: int, r1: int, r2: int, col1: int, n: int) -> float:
    return math.comb(r1, a) * math.comb(r2, col1 - a) / math.comb(n, col1)


def compute_fisher(a: int, b: int, c: int, d: int) -> tuple[float, float]:
    """Return (odds_ratio, two-sided p) for the 2x2 table."""
    a, b, c, d = (_count(a, "a"), _count(b, "b"),
                  _count(c, "c"), _count(d, "d"))
    r1, r2 = a + b, c + d
    col1, n = a + c, a + b + c + d
    if n == 0:
        return 1.0, 1.0
    odds = (a * d) / (b * c) if b and c else (math.inf if a and d else 1.0)
    lo = max(0, col1 - r2)
    hi = min(r1, col1)
    p_obs = _table_prob(a, r1, r2, col1, n)
    p = sum(_table_prob(x, r1, r2, col1, n)
            for x in range(lo, hi + 1)
            if _table_prob(x, r1, r2, col1, n) <= p_obs)
    return odds, min(1.0, p)


def score_fisher(data: object, alpha: float = DEFAULT_ALPHA) -> dict:
    alpha = _finite_float(alpha, "alpha")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be within (0, 1)")
    if isinstance(data, dict):
        a, b, c, d = data.get("a"), data.get("b"), data.get("c"), data.get("d")
    elif isinstance(data, list) and len(data) == 4:
        a, b, c, d = data
    else:
        raise ValueError("input: {'a': int, 'b': int, 'c': int, 'd': int} or a [a, b, c, d] list required")
    a, b, c, d = _count(a, "a"), _count(b, "b"), _count(c, "c"), _count(d, "d")
    odds, p = compute_fisher(a, b, c, d)
    return {
        "a": a, "b": b, "c": c, "d": d,
        "odds_ratio": round(odds, 4) if math.isfinite(odds) else None,
        "p": round(p, 4), "alpha": alpha, "significant": p <= alpha,
    }


def demo_data() -> dict:
    # a=9, b=1, c=1, d=9: p = 0.0011 — significant at 0.05.
    return {"a": 9, "b": 1, "c": 1, "d": 9}


def main(argv=None) -> int:
    ap = _ArgParser(description="Fisher exact test gate")
    ap.add_argument("--input", type=Path, help="2x2-table JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo table")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
    args = ap.parse_args(argv)
    if args.demo and args.input:
        print("--demo and --input are mutually exclusive", file=sys.stderr)
        return 2
    try:
        if args.demo:
            data = demo_data()
        elif args.input:
            data = _load_input(args.input)
        else:
            ap.print_help(sys.stderr)
            return 2
        result = score_fisher(data, args.alpha)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"Fisher a={result['a']} b={result['b']} c={result['c']} "
              f"d={result['d']} odds_ratio={result['odds_ratio']} "
              f"p={result['p']} alpha={result['alpha']}")
        print("SIGNIFICANT" if result["significant"] else "NOT SIGNIFICANT")
    return 0 if result["significant"] else 1


if __name__ == "__main__":
    sys.exit(main())
