#!/usr/bin/env python3
"""Pass@k gate (MIT-licensed, ft7 Wave 408, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to judge_kappa_gate
(W405) and retry_latency_budget (W402): scores per-problem sample
counts with the unbiased pass@k estimator (Chen et al. 2021):

    pass@k = 1 - C(n - c, k) / C(n, k)

where n = samples drawn for a problem and c = how many passed.
The gate averages pass@k over problems and compares it to a floor
(default 0.5). Exit 0 = mean >= floor, 1 = below floor, 2 = bad input.

Input JSON: a list of {"n": int, "c": int} problems, or
{"problems": [...]}. n >= 1, 0 <= c <= n, and k <= n for every
problem. Output is zero-leak: only problem counts, per-problem
pass@k values, and the mean — never problem ids or prompts.
Deterministic: no clock, no randomness.

W1559 input law: the floor must be finite and within [0, 1] (a NaN
floor silently fails every gate), and n <= _N_MAX — math.comb is
exact big-int arithmetic and superlinear (n=10**6, c=1, k=5*10**5
took 11.4s measured). --json is written allow_nan=False: strict JSON,
never NaN/Infinity.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_MIN_PASS_AT_K = 0.5

_N_MAX = 100_000


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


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


def pass_at_k(n: int, c: int, k: int) -> float:
    if not (_is_int(n) and _is_int(c) and _is_int(k)):
        raise ValueError("n, c, k must be integers")
    if n > _N_MAX:
        raise ValueError(f"n must be <= {_N_MAX} (comb cost guard); got n={_kind(n)}")
    if n < 1 or not 0 <= c <= n or k < 1 or k > n:
        raise ValueError(f"need n>=1, 0<=c<=n, 1<=k<=n; "
                         f"got n={_kind(n)} c={_kind(c)} k={_kind(k)}")
    if c == 0:
        return 0.0
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def score_pass_at_k(data: object, k: int = 1,
                    min_pass_at_k: float = DEFAULT_MIN_PASS_AT_K) -> dict:
    min_pass_at_k = _finite_float(min_pass_at_k, "min_pass_at_k")
    if not 0.0 <= min_pass_at_k <= 1.0:
        raise ValueError(f"min_pass_at_k must be within [0, 1]; got {_kind(min_pass_at_k)}")
    problems = data["problems"] if isinstance(data, dict) else data
    if not isinstance(problems, list) or not problems:
        raise ValueError("problems: non-empty list required")
    values = []
    for i, p in enumerate(problems):
        if not isinstance(p, dict) or not _is_int(p.get("n")) or not _is_int(p.get("c")):
            raise ValueError(f"problems[{i}]: {{'n': int, 'c': int}} required")
        try:
            values.append(pass_at_k(p["n"], p["c"], k))
        except ValueError as exc:
            raise ValueError(f"problems[{i}]: {exc}") from exc
    mean = sum(values) / len(values)
    return {"k": k, "n_problems": len(values),
            "per_problem": [round(v, 4) for v in values],
            "mean_pass_at_k": round(mean, 4),
            "min_pass_at_k": min_pass_at_k,
            "passes": mean >= min_pass_at_k}


def demo_data() -> dict:
    # k=3: n=10,c=3 -> 1 - C(7,3)/C(10,3) = 1 - 35/120 = 0.7083;
    # n=10,c=0 -> 0.0. Mean 0.3542, below the 0.5 default floor.
    return {"problems": [{"n": 10, "c": 3}, {"n": 10, "c": 0}]}


def main(argv=None) -> int:
    ap = _ArgParser(description="Pass@k gate")
    ap.add_argument("--input", type=Path, help="problems JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo problems")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--min-pass-at-k", type=float, default=DEFAULT_MIN_PASS_AT_K)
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
        result = score_pass_at_k(data, args.k, args.min_pass_at_k)
    except (ValueError, KeyError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=1, sort_keys=True, allow_nan=False))
    else:
        print(f"pass@{result['k']}={result['mean_pass_at_k']} "
              f"(min {result['min_pass_at_k']}) n_problems={result['n_problems']}")
        print("PASS" if result["passes"] else "BELOW FLOOR")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
