#!/usr/bin/env python3
"""Bootstrap percentile CI gate (MIT-licensed, ft5 Wave 1014, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to wilson_ci_gate (W411):
where Wilson uses a closed-form score interval, this gate resamples
the observed success proportion with a deterministic LCG (no `random`
module, no seed drift) and takes the 2.5/97.5 percentile band over
B bootstrap replicates. Same demo data as Wilson (42/50) so the two
gates are directly comparable on the same fixture.

Input JSON: {"correct": int, "total": int} (optionally with an "id"
field, which never surfaces in output — zero-leak).
Exit 0 = lower bound >= --min-lower, 1 = below floor, 2 = bad input.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_MIN_LOWER = 0.7
DEFAULT_RESAMPLES = 2000
DEFAULT_SEED = 20261231
_WORK_MAX = 50_000_000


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


def _lcg(state: int) -> tuple[int, float]:
    """Numerical Recipes LCG -> (new_state, uniform in [0, 1))."""
    state = (1664525 * state + 1013904223) & 0xFFFFFFFF
    return state, state / 2**32


def bootstrap_interval(correct: int, total: int, resamples: int = DEFAULT_RESAMPLES,
                       seed: int = DEFAULT_SEED, level: int = 95) -> tuple[float, float]:
    if not (_is_int(correct) and _is_int(total)):
        raise ValueError("correct and total must be integers")
    if not 0 <= correct <= total:
        raise ValueError(f"need 0 <= correct <= total; got {_kind(correct)}/{_kind(total)}")
    if total == 0:
        raise ValueError("total must be > 0")
    if not _is_int(resamples) or resamples < 100:
        raise ValueError("resamples must be an integer >= 100")
    if not _is_int(seed) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if level not in (90, 95, 99):
        raise ValueError(f"level must be 90, 95 or 99; got {_kind(level)}")
    # W597 work guard: the resample loop is O(total * resamples) LCG steps, so
    # one input field could otherwise pin a core for hours. Measured 4.6 M
    # steps/s, so 50 M is ~11 s worst case.
    if total * resamples > _WORK_MAX:
        raise ValueError(f"total * resamples must be <= {_WORK_MAX} (work guard); "
                         f"got {_kind(total)} * {_kind(resamples)}")
    p = correct / total
    state = seed
    stats = []
    for _ in range(resamples):
        hits = 0
        for _ in range(total):
            state, u = _lcg(state)
            if u < p:
                hits += 1
        stats.append(hits / total)
    stats.sort()
    alpha = (100 - level) / 100
    lo = stats[math.floor(alpha / 2 * resamples)]
    hi = stats[math.ceil((1 - alpha / 2) * resamples) - 1]
    return lo, hi


def score_bootstrap(data: object, min_lower: float = DEFAULT_MIN_LOWER,
                    resamples: int = DEFAULT_RESAMPLES,
                    seed: int = DEFAULT_SEED, level: int = 95) -> dict:
    if isinstance(min_lower, bool) or not isinstance(min_lower, (int, float)) \
            or not math.isfinite(min_lower) or not 0.0 <= min_lower <= 1.0:
        raise ValueError(f"min_lower must be finite in [0, 1]; got {_kind(min_lower)}")
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    if "correct" not in data or "total" not in data:
        raise ValueError("input needs 'correct' and 'total'")
    lo, hi = bootstrap_interval(data["correct"], data["total"], resamples, seed, level)
    return {"correct": data["correct"], "total": data["total"],
            "proportion": data["correct"] / data["total"],
            "lower": lo, "upper": hi, "min_lower": float(min_lower),
            "resamples": resamples, "seed": seed, "level": level,
            "passes": lo >= min_lower}


def demo_data() -> dict:
    # Same 42/50 fixture as wilson_ci_gate for direct comparison.
    return {"correct": 42, "total": 50}


def main(argv=None) -> int:
    ap = _ArgParser(description="Bootstrap percentile CI gate")
    ap.add_argument("--input", help="JSON file with correct/total")
    ap.add_argument("--demo", action="store_true", help="score built-in 42/50 demo")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--min-lower", type=float, default=DEFAULT_MIN_LOWER)
    ap.add_argument("--resamples", type=int, default=DEFAULT_RESAMPLES)
    ap.add_argument("--level", type=int, default=95, choices=[90, 95, 99],
                    help="confidence level (default 95)")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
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
            ap.error("give --demo or --input")
        result = score_bootstrap(data, args.min_lower, args.resamples, args.seed, args.level)
    except (ValueError, json.JSONDecodeError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=1, sort_keys=True, allow_nan=False))
    else:
        verdict = "PASS" if result["passes"] else "BELOW FLOOR"
        print(f"Bootstrap CI [{result['lower']:.4f}, {result['upper']:.4f}] "
              f"({result['level']}% p={result['proportion']:.2f} ({result['correct']}/{result['total']}) "
              f"min_lower={result['min_lower']} B={result['resamples']} seed={result['seed']}")
        print(verdict)
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
