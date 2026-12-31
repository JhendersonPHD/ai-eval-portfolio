#!/usr/bin/env python3
"""ROUGE-L gate (MIT-licensed, ft7 Wave 426, L3 Portfolio).

Longest-common-subsequence F1 for generated text vs reference text
(Lin, 2004): P = LCS/|prediction|, R = LCS/|reference|, F1 harmonic
mean, macro-averaged over pairs. Stdlib only, zero-leak output
(counts/numbers only, no answer text). Exit 0 pass, 1 fail, 2 usage/IO.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

DEFAULT_MIN_F1 = 0.5
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def lcs_length(a: list[str], b: list[str]) -> int:
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    for token in a:
        cur = [0] * (len(b) + 1)
        for j, other in enumerate(b, 1):
            cur[j] = prev[j - 1] + 1 if token == other else max(prev[j], cur[j - 1])
        prev = cur
    return prev[-1]


def rouge_l(prediction: str, reference: str) -> dict:
    if not isinstance(prediction, str) or not isinstance(reference, str):
        raise ValueError("prediction and reference must be strings")
    pred, ref = tokenize(prediction), tokenize(reference)
    lcs = lcs_length(pred, ref)
    precision = lcs / len(pred) if pred else 0.0
    recall = lcs / len(ref) if ref else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(f1, 4), "lcs": lcs,
            "pred_tokens": len(pred), "ref_tokens": len(ref)}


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


def _finite_float(v: object, name: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a finite number; got {v}")
    return float(v)


def score_rouge_l(data: object, min_f1: float = DEFAULT_MIN_F1) -> dict:
    min_f1 = _finite_float(min_f1, "min_f1")
    if not 0.0 <= min_f1 <= 1.0:
        raise ValueError(f"min_f1 must be in [0, 1]; got {min_f1}")
    if not isinstance(data, list) or not data:
        raise ValueError("input must be a non-empty JSON list of {prediction, reference} pairs")
    scores = []
    for i, pair in enumerate(data):
        if not isinstance(pair, dict) or not isinstance(pair.get("prediction"), str) \
                or not isinstance(pair.get("reference"), str) \
                or not pair["prediction"].strip() or not pair["reference"].strip():
            raise ValueError(f"pair {i} needs non-empty string prediction and reference")
        scores.append(rouge_l(pair["prediction"], pair["reference"]))
    mean = sum(s["f1"] for s in scores) / len(scores)
    return {"passes": mean >= min_f1, "min_f1": min_f1, "mean_f1": round(mean, 4),
            "n_pairs": len(scores), "pairs": scores}


def demo_data() -> list[dict]:
    # 1) identical -> F1 1.0; 2) LCS 3/3 pred, 3/5 ref -> P=1.0, R=0.6, F1=0.75;
    # 3) no overlap -> 0.0. Macro mean = 1.75/3 = 0.5833 PASS at 0.5.
    return [
        {"prediction": "the cat sat on the mat", "reference": "the cat sat on the mat"},
        {"prediction": "the cat sat", "reference": "the cat sat on mat"},
        {"prediction": "dog runs fast", "reference": "cat sleeps"},
    ]


class _ArgParser(argparse.ArgumentParser):
    """ArgumentParser whose errors never quote an argv token (CWE-209)."""

    def error(self, message: str):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: invalid command line (argument value withheld)",
              file=sys.stderr)
        raise SystemExit(2)


def main(argv=None) -> int:
    ap = _ArgParser(description="ROUGE-L gate")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--input", help="JSON file: list of {prediction, reference}")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-f1", type=float, default=DEFAULT_MIN_F1)
    args = ap.parse_args(argv)
    if args.demo == bool(args.input):
        print("error: pass exactly one of --demo or --input", file=sys.stderr)
        return 2
    try:
        data = demo_data() if args.demo else _load_input(args.input)
        result = score_rouge_l(data, args.min_f1)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    else:
        print(f"{'PASS' if result['passes'] else 'FAIL'} mean_f1={result['mean_f1']} "
              f"min_f1={result['min_f1']} n_pairs={result['n_pairs']}")
    return 0 if result["passes"] else 1


if __name__ == "__main__":
    sys.exit(main())
