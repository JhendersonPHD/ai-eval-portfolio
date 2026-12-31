#!/usr/bin/env python3
"""AUROC gate (MIT-licensed, et1 Wave 1560, L3 Portfolio).

Standalone, stdlib-only, offline. Companion to wilson_ci_gate,
pass_at_k_gate, judge_kappa_gate and f1_gate: reports ROC AUC for
binary labels and gates it against a floor (default 0.8), so a
ranker that only separates on a lucky threshold still has to rank
positives above negatives overall. Exit 0 = AUC >= floor,
1 = below floor, 2 = bad input.

AUC via the Mann-Whitney U statistic with average ranks for ties:
    AUC = (sum of ranks of positives - n_pos*(n_pos+1)/2) / (n_pos*n_neg)
Ties contribute 0.5 per pair, matching the trapezoidal ROC area.

Input JSON: {"samples": [{"label": 0|1, "score": finite number}, ...]}
or a bare list of such samples. Both classes required, >= 1 sample
per class. Extra keys on a sample are ignored (never echoed).

Output is zero-leak: only counts, AUC, and the gate verdict — never
ids, scores, or any other sample field. Deterministic: no clock,
no randomness. --json is written allow_nan=False (strict JSON).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

DEFAULT_MIN_AUROC = 0.8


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


def _average_ranks(scores: list[float]) -> list[float]:
    """1-based ranks; tied scores share the mean rank of their block."""
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    ranks = [0.0] * len(scores)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        mean_rank = (i + j) / 2.0 + 1.0  # 1-based mean of ranks i+1..j+1
        for k in range(i, j + 1):
            ranks[order[k]] = mean_rank
        i = j + 1
    return ranks


def compute_auroc(samples: list[dict]) -> float:
    if not samples:
        raise ValueError("samples: non-empty list required")
    labels: list[int] = []
    scores: list[float] = []
    for i, s in enumerate(samples):
        if not isinstance(s, dict):
            raise ValueError(f"samples[{i}]: {{'label': 0|1, 'score': number}} required")
        label = s.get("label")
        if isinstance(label, bool) or label not in (0, 1):
            raise ValueError(f"samples[{i}]: label must be 0 or 1; got {_kind(label)}")
        labels.append(int(label))
        scores.append(_finite_float(s.get("score"), f"samples[{i}].score"))
    n_pos = labels.count(1)
    n_neg = len(labels) - n_pos
    if n_pos < 1 or n_neg < 1:
        raise ValueError("need both classes present (label 0 and label 1)")
    ranks = _average_ranks(scores)
    rank_sum_pos = sum(r for r, lab in zip(ranks, labels) if lab == 1)
    return (rank_sum_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def score_auroc(data: object, min_auroc: float = DEFAULT_MIN_AUROC) -> dict:
    min_auroc = _finite_float(min_auroc, "min_auroc")
    if not 0.0 <= min_auroc <= 1.0:
        raise ValueError(f"min_auroc must be within [0, 1]; got {_kind(min_auroc)}")
    samples = data.get("samples") if isinstance(data, dict) else data
    if not isinstance(samples, list) or not samples:
        raise ValueError("input: {'samples': [...]} or a non-empty list of samples required")
    auroc = compute_auroc(samples)
    return {
        "n": len(samples),
        "n_positives": sum(1 for s in samples if s["label"] == 1),
        "n_negatives": sum(1 for s in samples if s["label"] == 0),
        "auroc": round(auroc, 4),
        "min_auroc": min_auroc,
        "passes": auroc >= min_auroc,
    }


def demo_data() -> dict:
    # 14/16 positive-negative pairs ranked correctly: AUC 0.875,
    # clears the 0.8 default floor without being perfect.
    return {"samples": [
        {"label": 1, "score": 0.9}, {"label": 1, "score": 0.8},
        {"label": 1, "score": 0.7}, {"label": 1, "score": 0.25},
        {"label": 0, "score": 0.3}, {"label": 0, "score": 0.2},
        {"label": 0, "score": 0.1}, {"label": 0, "score": 0.35},
    ]}


def main(argv=None) -> int:
    ap = _ArgParser(description="AUROC gate")
    ap.add_argument("--input", type=Path, help="samples JSON file")
    ap.add_argument("--demo", action="store_true", help="score built-in demo samples")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--min-auroc", type=float, default=DEFAULT_MIN_AUROC)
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
        result = score_auroc(data, args.min_auroc)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"AUROC {result['auroc']} "
              f"({result['n_positives']} pos / {result['n_negatives']} neg, n={result['n']}) "
              f"min_auroc={result['min_auroc']}")
        print("PASS" if result["passes"] else "BELOW FLOOR")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
