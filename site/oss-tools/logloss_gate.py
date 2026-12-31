#!/usr/bin/env python3
"""Log-loss gate (MIT-licensed, et1 Wave 1567, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to brier_gate (squared
error) and ece_gate (bin aggregates): reports the mean log-loss for
per-sample probabilities and gates it against a ceiling (default
ln 2 ~= 0.6931, the constant 0.5 forecast). Log-loss punishes
confident mistakes harder than Brier. Exit 0 = log-loss <= ceiling,
1 = above ceiling, 2 = bad input.

Log-loss: mean over samples of -(y*ln p + (1-y)*ln(1-p)), p in
[0, 1], y in {0, 1}. Probabilities are clipped to [1e-15, 1-1e-15]
so p=0/1 stay finite. Lower is better; 0 = perfect, ln 2 = coin flip.

Input JSON: {"samples": [{"label": 0|1, "prob": finite number in
[0,1]}, ...]} or a bare list of such samples. Extra keys ignored
(never echoed). Output is zero-leak: only counts, log-loss, verdict.
Deterministic: no clock, no randomness. --json uses allow_nan=False.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_MAX_LOGLOSS = 0.6931
_EPS = 1e-15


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


def compute_logloss(samples: list[dict]) -> float:
    if not samples:
        raise ValueError("samples: non-empty list required")
    total = 0.0
    for i, s in enumerate(samples):
        if not isinstance(s, dict):
            raise ValueError(f"samples[{i}]: {{'label': 0|1, 'prob': number}} required")
        label = s.get("label")
        if isinstance(label, bool) or label not in (0, 1):
            raise ValueError(f"samples[{i}]: label must be 0 or 1; got {_kind(label)}")
        prob = _finite_float(s.get("prob"), f"samples[{i}].prob")
        if not 0.0 <= prob <= 1.0:
            raise ValueError(f"samples[{i}]: prob must be within [0, 1]; got {_kind(prob)}")
        p = min(max(prob, _EPS), 1.0 - _EPS)
        total += -(int(label) * math.log(p) + (1 - int(label)) * math.log(1.0 - p))
    return total / len(samples)


def score_logloss(data: object, max_logloss: float = DEFAULT_MAX_LOGLOSS) -> dict:
    max_logloss = _finite_float(max_logloss, "max_logloss")
    if not 0.0 <= max_logloss <= 10.0:
        raise ValueError(f"max_logloss must be within [0, 10]; got {_kind(max_logloss)}")
    samples = data.get("samples") if isinstance(data, dict) else data
    if not isinstance(samples, list) or not samples:
        raise ValueError("input: {'samples': [...]} or a non-empty list of samples required")
    loss = compute_logloss(samples)
    return {
        "n": len(samples),
        "n_positives": sum(1 for s in samples if s["label"] == 1),
        "n_negatives": sum(1 for s in samples if s["label"] == 0),
        "logloss": round(loss, 4),
        "max_logloss": max_logloss,
        "passes": loss <= max_logloss,
    }


def demo_data() -> dict:
    # -(ln 0.9 + ln 0.8 + ln 0.8 + ln 0.9) / 4 = 0.1643 — well under ln 2.
    return {"samples": [
        {"label": 1, "prob": 0.9}, {"label": 1, "prob": 0.8},
        {"label": 0, "prob": 0.2}, {"label": 0, "prob": 0.1},
    ]}


def main(argv=None) -> int:
    ap = _ArgParser(description="Log-loss gate")
    ap.add_argument("--input", type=Path, help="samples JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo samples")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--max-logloss", type=float, default=DEFAULT_MAX_LOGLOSS)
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
        result = score_logloss(data, args.max_logloss)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"Log-loss {result['logloss']} "
              f"({result['n_positives']} pos / {result['n_negatives']} neg, n={result['n']}) "
              f"max_logloss={result['max_logloss']}")
        print("PASS" if result["passes"] else "ABOVE CEILING")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
