#!/usr/bin/env python3
"""Judge-agreement kappa gate (MIT-licensed, ft7 Wave 405, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to retry_latency_budget
(W402) and mcp_recovery_scorer: measures Cohen's kappa between two
judges labelling the same items, and gates it against a floor
(default 0.6). Exit 0 = kappa >= floor, 1 = below floor, 2 = bad input.

Input JSON, either form:
    {"judge_a": ["pass", "fail", ...], "judge_b": ["pass", ...]}
    {"pairs": [["pass", "pass"], ["pass", "fail"], ...]}
Labels must be non-empty strings, the two sides equal length and
non-empty. Kappa = (po - pe) / (1 - pe), po = observed agreement,
pe = chance agreement from the two judges' marginals. When pe == 1
(both judges used a single label) kappa is defined as 1.0 if they
agree everywhere, else 0.0.

Output is zero-leak: only n, agreement counts, the confusion matrix
(label -> label counts) and kappa — never item ids or free text.
Deterministic: no clock, no randomness.

W1559 input law: the floor must be finite and within [-1, 1] (a NaN
floor silently fails every gate; kappa itself lives in [-1, 1]).
--json is written allow_nan=False: strict JSON, never NaN/Infinity.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

DEFAULT_MIN_KAPPA = 0.6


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


def _validate_labels(values: object, name: str) -> list[str]:
    if not isinstance(values, list) or not values:
        raise ValueError(f"{name}: non-empty list required")
    for i, v in enumerate(values):
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"{name}[{i}]: non-empty string required")
    return list(values)


def _extract_pairs(data: object) -> list[tuple[str, str]]:
    if isinstance(data, dict) and "pairs" in data:
        pairs = data["pairs"]
        if not isinstance(pairs, list) or not pairs:
            raise ValueError("pairs: non-empty list required")
        out = []
        for i, p in enumerate(pairs):
            if not isinstance(p, (list, tuple)) or len(p) != 2:
                raise ValueError(f"pairs[{i}]: [judge_a, judge_b] pair required")
            out.append((_validate_labels([p[0]], f"pairs[{i}][0]")[0],
                        _validate_labels([p[1]], f"pairs[{i}][1]")[0]))
        return out
    if isinstance(data, dict) and "judge_a" in data and "judge_b" in data:
        a = _validate_labels(data["judge_a"], "judge_a")
        b = _validate_labels(data["judge_b"], "judge_b")
        if len(a) != len(b):
            raise ValueError("judge_a and judge_b must have the same length")
        return list(zip(a, b))
    raise ValueError("input: {'judge_a', 'judge_b'} or {'pairs': [[a, b], ...]} required")


def score_kappa(data: object, min_kappa: float = DEFAULT_MIN_KAPPA) -> dict:
    min_kappa = _finite_float(min_kappa, "min_kappa")
    if not -1.0 <= min_kappa <= 1.0:
        raise ValueError(f"min_kappa must be within [-1, 1]; got {_kind(min_kappa)}")
    pairs = _extract_pairs(data)
    n = len(pairs)
    agree = sum(1 for a, b in pairs if a == b)
    po = agree / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum((ca[k] / n) * (cb[k] / n) for k in set(ca) | set(cb))
    kappa = 1.0 if pe == 1.0 and po == 1.0 else (0.0 if pe == 1.0 else (po - pe) / (1 - pe))
    confusion: dict[str, dict[str, int]] = {}
    for a, b in pairs:
        confusion.setdefault(a, Counter())[b] += 1
    return {
        "n": n,
        "agreements": agree,
        "observed_agreement": round(po, 4),
        "expected_agreement": round(pe, 4),
        "kappa": round(kappa, 4),
        "min_kappa": min_kappa,
        "passes": kappa >= min_kappa,
        "confusion": {a: dict(sorted(cb.items())) for a, cb in sorted(confusion.items())},
    }


def demo_data() -> dict:
    # 8/10 agree; both marginals 7 pass / 3 fail -> po=0.8, pe=0.58,
    # kappa = 0.22/0.42 = 0.5238 (below the 0.6 default floor).
    return {"pairs": [["pass", "pass"]] * 6 + [["fail", "fail"]] * 2
            + [["pass", "fail"], ["fail", "pass"]]}


def main(argv=None) -> int:
    ap = _ArgParser(description="Judge-agreement kappa gate")
    ap.add_argument("--input", type=Path, help="labels JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo labels")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--min-kappa", type=float, default=DEFAULT_MIN_KAPPA)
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
        result = score_kappa(data, args.min_kappa)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=1, sort_keys=True, allow_nan=False))
    else:
        print(f"kappa={result['kappa']} (min {result['min_kappa']}) "
              f"n={result['n']} agreements={result['agreements']} "
              f"po={result['observed_agreement']} pe={result['expected_agreement']}")
        print("PASS" if result["passes"] else "BELOW FLOOR")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
