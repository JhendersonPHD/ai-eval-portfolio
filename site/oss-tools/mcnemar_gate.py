#!/usr/bin/env python3
"""McNemar paired-comparison gate (MIT-licensed, et1 Wave 1569, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to auroc_gate / f1_gate /
mcc_gate: compares two classifiers on the SAME items via the
discordant counts only — b = A right, B wrong; c = A wrong, B right.
Items both get right or both get wrong carry no signal and are
ignored. Exit 0 = significant at alpha, 1 = not significant,
2 = bad input.

Chi-square statistic with Yates continuity correction:
    chi2 = (|b - c| - 1)^2 / (b + c)   (0 when b + c == 0)
p-value for df=1: p = erfc(sqrt(chi2 / 2)). Default alpha 0.05.
A significant result means the two classifiers differ on the paired
items; it does not say which is better (read b vs c for that).

Input JSON: {"b": int >= 0, "c": int >= 0} (extra keys ignored,
never echoed) or a bare list [b, c]. Output is zero-leak: only b, c,
chi2, p, alpha, verdict. Deterministic: no clock, no randomness.
--json uses allow_nan=False.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_ALPHA = 0.05

# Counts are squared and divided, so an integer beyond float64 range overflows
# the division. Reject above 2**53, the largest integer float64 represents
# exactly, instead of crashing with OverflowError.
_INT_MAX = 2 ** 53


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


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


def compute_mcnemar(b: int, c: int) -> tuple[float, float]:
    b = _count(b, "b")
    c = _count(c, "c")
    if b + c == 0:
        return 0.0, 1.0
    chi2 = (abs(b - c) - 1) ** 2 / (b + c)
    return chi2, math.erfc(math.sqrt(chi2 / 2))

def compute_exact_mcnemar(b: int, c: int) -> float:
    """Exact two-sided binomial p-value: 2 * P(X <= min(b, c)), X ~ Bin(b+c, 0.5), capped at 1.0."""
    b = _count(b, "b")
    c = _count(c, "c")
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def score_mcnemar(data: object, alpha: float = DEFAULT_ALPHA, exact: bool = False) -> dict:
    alpha = _finite_float(alpha, "alpha")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be within (0, 1)")
    if isinstance(data, dict):
        b, c = data.get("b"), data.get("c")
    elif isinstance(data, list) and len(data) == 2:
        b, c = data
    else:
        raise ValueError("input: {'b': int, 'c': int} or a [b, c] pair required")
    b, c = _count(b, "b"), _count(c, "c")
    chi2, p = compute_mcnemar(b, c)
    if exact:
        p = compute_exact_mcnemar(b, c)
    result = {
        "b": b, "c": c, "discordant": b + c,
        "chi2": round(chi2, 4), "p": round(p, 4),
        "alpha": alpha, "significant": p <= alpha,
    }
    if exact:
        result["method"] = "exact"
    return result


def demo_data() -> dict:
    # b=12, c=3: chi2 = 64/15 = 4.2667, p ~= 0.0389 — significant at 0.05.
    return {"b": 12, "c": 3}


def main(argv=None) -> int:
    ap = _ArgParser(description="McNemar paired-comparison gate")
    ap.add_argument("--input", type=Path, help="discordant-counts JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo counts")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
    ap.add_argument("--exact", action="store_true",
                    help="exact two-sided binomial p-value instead of chi-square")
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
        result = score_mcnemar(data, args.alpha, exact=args.exact)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"McNemar b={result['b']} c={result['c']} chi2={result['chi2']} "
              f"p={result['p']} alpha={result['alpha']}"
              + (" method=exact" if result.get("method") == "exact" else ""))
        print("SIGNIFICANT" if result["significant"] else "NOT SIGNIFICANT")
    return 0 if result["significant"] else 1


if __name__ == "__main__":
    sys.exit(main())
