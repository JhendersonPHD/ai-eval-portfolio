#!/usr/bin/env python3
"""MCC gate (MIT-licensed, ft7 Wave 420, L3 Portfolio).

Gate a binary classifier on the Matthews correlation coefficient,
computed from confusion-matrix counts only (zero-leak: no ids, no
text, no labels). Unlike F1, MCC uses all four cells, so a model that
never predicts positive cannot score well by luck alone.

    MCC = (TP*TN - FP*FN) / sqrt((TP+FP)(TP+FN)(TN+FP)(TN+FN))

0.0 when the denominator is 0 (a degenerate margin, e.g. no predicted
positives and no actual positives). A list of aggregates is summed
first, then scored once. Exit 0 = passes, 1 = below floor, 2 = bad
input. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_MIN_MCC = 0.6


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


def mcc_from_counts(tp: int, fp: int, fn: int, tn: int = 0) -> dict:
    for name, v in (("tp", tp), ("fp", fp), ("fn", fn), ("tn", tn)):
        if not _is_int(v) or v < 0:
            raise ValueError(f"{name} must be a non-negative integer; got {_kind(v)}")
    if tp + fp + fn + tn < 1:
        raise ValueError("at least one count must be > 0")
    try:
        denom = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    except OverflowError:
        # W597: counts past float64 range crashed math.sqrt with a traceback.
        raise ValueError("counts exceed the float64 range; "
                         "summed confusion counts must be <= 2**53") from None
    mcc = (tp * tn - fp * fn) / denom if denom else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "mcc": round(mcc, 4)}


def score_mcc(data: object, min_mcc: float = DEFAULT_MIN_MCC) -> dict:
    min_mcc = _finite_float(min_mcc, "min_mcc")
    if not -1.0 <= min_mcc <= 1.0:
        raise ValueError(f"min_mcc must be within [-1, 1]; got {_kind(min_mcc)}")
    aggregates = data if isinstance(data, list) else [data]
    if not aggregates:
        raise ValueError("input: non-empty list or single aggregate required")
    tp = fp = fn = tn = 0
    for i, a in enumerate(aggregates):
        if not isinstance(a, dict):
            raise ValueError(f"aggregate[{i}]: dict required")
        vals = {}
        for key in ("tp", "fp", "fn", "tn"):
            v = a.get(key, 0 if key == "tn" else None)
            if not _is_int(v) or v < 0:
                raise ValueError(f"aggregate[{i}]: {key} must be a non-negative integer; "
                                 f"got {_kind(v)}")
            vals[key] = v
        if sum(vals.values()) < 1:
            raise ValueError(f"aggregate[{i}]: at least one count must be > 0")
        tp += vals["tp"]; fp += vals["fp"]; fn += vals["fn"]; tn += vals["tn"]
    result = mcc_from_counts(tp, fp, fn, tn)
    result["min_mcc"] = min_mcc
    result["passes"] = result["mcc"] >= min_mcc
    return result


def demo_data() -> dict:
    # Same counts as the f1_gate demo (TP=38 FP=12 FN=10 TN=40):
    # MCC = 1400 / sqrt(50*48*52*50) = 0.5604, below the 0.6 floor
    # even though F1 was 0.7755 — MCC punishes the 12 false positives.
    return {"tp": 38, "fp": 12, "fn": 10, "tn": 40}


def main(argv=None) -> int:
    ap = _ArgParser(description="MCC gate")
    ap.add_argument("--input", type=Path, help="aggregate JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo aggregate")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--min-mcc", type=float, default=DEFAULT_MIN_MCC)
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
        result = score_mcc(data, args.min_mcc)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"MCC={result['mcc']} (tp={result['tp']} fp={result['fp']} "
              f"fn={result['fn']} tn={result['tn']}) min_mcc={result['min_mcc']}")
        print("PASS" if result["passes"] else "BELOW FLOOR")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
