#!/usr/bin/env python3
"""Token-F1 gate (MIT-licensed, ft7 Wave 423, L3 Portfolio).

Gate generated answers on SQuAD-style token-level F1 against gold answers
— distinct from f1_gate.py (classification F1 from confusion counts).
Tokenization: lowercase, split on runs of non-alphanumeric characters
(SQuAD v1 convention). Overlap is a multiset (Counter) intersection, so
repeated tokens count with multiplicity. Per pair:

    precision = common / len(pred_tokens)   (1.0 when both empty)
    recall    = common / len(gold_tokens)   (1.0 when both empty)
    F1        = 2 * P * R / (P + R)         (0.0 when P + R == 0)

A list of pairs is scored per pair and macro-averaged (the SQuAD
convention), never pooled. Zero-leak: output carries counts and numbers
only — no ids, no answer text. Exit 0 = passes, 1 = below floor,
2 = bad input. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

DEFAULT_MIN_F1 = 0.8
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def token_f1(prediction: str, gold: str) -> dict:
    if not isinstance(prediction, str) or not isinstance(gold, str):
        raise TypeError("prediction and gold must be strings")
    pred_tokens = tokenize(prediction)
    gold_tokens = tokenize(gold)
    if not pred_tokens and not gold_tokens:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0,
                "common": 0, "pred_tokens": 0, "gold_tokens": 0}
    common = sum((Counter(pred_tokens) & Counter(gold_tokens)).values())
    precision = common / len(pred_tokens) if pred_tokens else 0.0
    recall = common / len(gold_tokens) if gold_tokens else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(f1, 4), "common": common,
            "pred_tokens": len(pred_tokens), "gold_tokens": len(gold_tokens)}


def _finite_float(v: object, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a finite number; got {v}")
    return float(v)


def score_token_f1(data: object, min_f1: float = DEFAULT_MIN_F1) -> dict:
    min_f1 = _finite_float(min_f1, "min_f1")
    if not 0.0 <= min_f1 <= 1.0:
        raise ValueError(f"min_f1 must be within [0, 1]; got {min_f1}")
    pairs = data if isinstance(data, list) else [data]
    if not pairs:
        raise ValueError("input: non-empty list or single pair required")
    scores = []
    for i, pair in enumerate(pairs):
        if not isinstance(pair, dict):
            raise ValueError(f"pair[{i}]: dict required")
        pred, gold = pair.get("prediction"), pair.get("gold")
        if not isinstance(pred, str) or not isinstance(gold, str) \
                or not pred.strip() or not gold.strip():
            raise ValueError(f"pair[{i}]: prediction and gold must be non-empty strings")
        scores.append(token_f1(pred, gold))
    mean_f1 = round(sum(s["f1"] for s in scores) / len(scores), 4)
    return {"n": len(scores), "mean_f1": mean_f1, "min_f1": min_f1,
            "passes": mean_f1 >= min_f1,
            "pairs": [{"precision": s["precision"], "recall": s["recall"],
                       "f1": s["f1"], "common": s["common"],
                       "pred_tokens": s["pred_tokens"],
                       "gold_tokens": s["gold_tokens"]} for s in scores]}


def demo_data() -> list[dict]:
    # Pair 1 exact (F1=1.0); pair 2 missing one gold token (F1=0.9091);
    # pair 3 partial overlap 3/5 (F1=0.6). Macro mean = 0.8364.
    return [
        {"prediction": "the cat sat on the mat",
         "gold": "the cat sat on the mat"},
        {"prediction": "paris is capital of france",
         "gold": "paris is the capital of france"},
        {"prediction": "a quick brown fox leaps",
         "gold": "the quick brown fox jumps"},
    ]


class _ArgParser(argparse.ArgumentParser):
    """ArgumentParser whose errors never quote an argv token (CWE-209)."""

    def error(self, message: str):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: invalid command line (argument value withheld)",
              file=sys.stderr)
        raise SystemExit(2)


def main(argv=None) -> int:
    ap = _ArgParser(description="Token-F1 gate")
    ap.add_argument("--input", type=Path, help="pair JSON file (single pair or list)")
    ap.add_argument("--demo", action="store_true", help="score built-in demo pairs")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--min-f1", type=float, default=DEFAULT_MIN_F1)
    args = ap.parse_args(argv)
    if args.demo and args.input:
        print("--demo and --input are mutually exclusive", file=sys.stderr)
        return 2
    try:
        if args.demo:
            data = demo_data()
        elif args.input:
            data = json.loads(args.input.read_text(encoding="utf-8"))
        else:
            ap.print_help(sys.stderr)
            return 2
        result = score_token_f1(data, args.min_f1)
        payload = (json.dumps(result, indent=1, sort_keys=True, allow_nan=False)
                   if args.json else None)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if payload is not None:
        print(payload)
    else:
        print(f"mean token F1={result['mean_f1']} (n={result['n']} pairs) "
              f"min_f1={result['min_f1']}")
        print("PASS" if result["passes"] else "BELOW FLOOR")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
