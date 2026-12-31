#!/usr/bin/env python3
"""Wilson CI gate (MIT-licensed, ft7 Wave 411, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to pass_at_k_gate
(W408), judge_kappa_gate (W405) and retry_latency_budget (W402):
reports the Wilson score interval for a success proportion and
gates its LOWER bound against a floor (default 0.7), so a small
sample cannot pass on a lucky point estimate alone. Exit 0 = lower
>= floor, 1 = below floor, 2 = bad input.

Wilson interval (z = 1.96 for 95%):
    denom = 1 + z^2/n
    centre = (p + z^2/(2n)) / denom
    half = z * sqrt(p(1-p)/n + z^2/(4n^2)) / denom

Input JSON: {"correct": int, "total": int}, or a list of such
aggregates (summed). total >= 1, 0 <= correct <= total.

W1559 input law: z and min_lower must be finite numbers and the floor
within [0, 1] (a NaN floor silently fails every gate; a floor outside
[0, 1] makes the gate vacuous); summed total <= 2**53, the exact
float64 integer range past which the interval math OverflowError'd.
--json is written allow_nan=False: strict JSON, never NaN/Infinity.

Output is zero-leak: only correct/total, interval, and the gate
verdict — never ids. Deterministic: no clock, no randomness.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_Z = 1.96
DEFAULT_MIN_LOWER = 0.7


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


_INT_MAX = 2 ** 53


def _kind(v: object) -> str:
    """JSON type name of v.

    W597 zero-leak law: a validation error reports the TYPE of the offending
    field, never its value, so a malformed input document can never echo its
    content to stderr (CWE-209). Duplicated per file on purpose: every gate is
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


def _load_input(path: Path) -> object:
    """Parse a JSON input file without echoing its path or content (CWE-209).

    OSError, UnicodeDecodeError, RecursionError and JSONDecodeError all carry
    the offending path, bytes or fragment in their default text, so each is
    replaced by a fixed, value-free message.
    """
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
    """ArgumentParser whose errors never quote an argv token.

    argparse renders the offending value verbatim ("invalid float value: ...",
    "invalid choice: ...", "unrecognized arguments: ..."), so a value passed on
    the command line reaches stderr. Print usage plus a value-free line
    instead (CWE-209).
    """

    def error(self, message: str):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: invalid command line (argument value withheld)",
              file=sys.stderr)
        raise SystemExit(2)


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


def wilson_interval(correct: int, total: int, z: float = DEFAULT_Z) -> tuple[float, float]:
    if not (_is_int(correct) and _is_int(total)):
        raise ValueError("correct and total must be integers")
    if total < 1 or not 0 <= correct <= total:
        raise ValueError(f"need total>=1 and 0<=correct<=total; "
                         f"got correct={_kind(correct)} total={_kind(total)}")
    if total > _INT_MAX:
        raise ValueError(f"total must be <= 2**53 ({_INT_MAX}) for exact float math; "
                         f"got {_kind(total)}")
    z = _finite_float(z, "z")
    if z <= 0:
        raise ValueError("z must be a positive number")
    p = correct / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def score_wilson(data: object, z: float = DEFAULT_Z,
                 min_lower: float = DEFAULT_MIN_LOWER) -> dict:
    z = _finite_float(z, "z")
    min_lower = _finite_float(min_lower, "min_lower")
    if not 0.0 <= min_lower <= 1.0:
        raise ValueError(f"min_lower must be within [0, 1]; got {_kind(min_lower)}")
    aggregates = data if isinstance(data, list) else [data]
    if not aggregates:
        raise ValueError("input: non-empty list or single aggregate required")
    correct = total = 0
    for i, a in enumerate(aggregates):
        if not isinstance(a, dict) or not _is_int(a.get("correct")) or not _is_int(a.get("total")):
            raise ValueError(f"aggregate[{i}]: {{'correct': int, 'total': int}} required")
        if a["total"] < 1 or not 0 <= a["correct"] <= a["total"]:
            raise ValueError(f"aggregate[{i}]: need total>=1 and 0<=correct<=total")
        correct += a["correct"]
        total += a["total"]
    lower, upper = wilson_interval(correct, total, z)
    return {"correct": correct, "total": total,
            "proportion": round(correct / total, 4),
            "z": z, "lower": round(lower, 4), "upper": round(upper, 4),
            "min_lower": min_lower, "passes": lower >= min_lower}


def demo_data() -> dict:
    # 42/50 = 0.84, but the 95% Wilson lower bound is ~0.71 — a
    # small sample barely clears the 0.7 default floor.
    return {"correct": 42, "total": 50}


def main(argv=None) -> int:
    ap = _ArgParser(description="Wilson CI gate")
    ap.add_argument("--input", type=Path, help="aggregate JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo aggregate")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--z", type=float, default=DEFAULT_Z)
    ap.add_argument("--min-lower", type=float, default=DEFAULT_MIN_LOWER)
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
        result = score_wilson(data, args.z, args.min_lower)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"Wilson CI [{result['lower']}, {result['upper']}] "
              f"p={result['proportion']} ({result['correct']}/{result['total']}) "
              f"min_lower={result['min_lower']}")
        print("PASS" if result["passes"] else "BELOW FLOOR")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
