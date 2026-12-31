#!/usr/bin/env python3
"""ROUGE-L F1 + exact-match scorer over JSONL prediction/reference pairs.

Input: one record per item, ``{"prediction": str, "reference": str}``
(or ``"references": [str, ...]``; aliases ``hypothesis``/``candidate``
and ``gold`` accepted). ``--input -`` reads stdin.

ROUGE-L (Lin 2004): LCS length over lowercase word tokens.
Precision = LCS / len(prediction), recall = LCS / len(reference),
F1 = harmonic mean. Both empty -> F1 1.0; exactly one empty -> 0.0.
With multiple references the best (max F1) reference wins.
Exact match compares token-normalized text (lowercase, punctuation
and whitespace collapsed), so case/whitespace-only differences match.

Aggregates are means over records. ``--min-f1`` sets a floor: exit 2
iff the mean ROUGE-L F1 is below it. Stdlib only, offline, clockless.
Schema ``continuous/rouge-l/v1``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

SCHEMA = "continuous/rouge-l/v1"
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def lcs_length(a: list[str], b: list[str]) -> int:
    """Longest common subsequence length, O(len(a)*len(b)) DP, one row."""
    if len(a) < len(b):
        a, b = b, a
    prev = [0] * (len(b) + 1)
    for tok in a:
        cur = [0] * (len(b) + 1)
        for j, btok in enumerate(b, start=1):
            cur[j] = prev[j - 1] + 1 if tok == btok else max(prev[j], cur[j - 1])
        prev = cur
    return prev[-1]


def rouge_l(prediction: str, reference: str) -> dict:
    pred, ref = tokenize(prediction), tokenize(reference)
    if not pred and not ref:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0, "lcs": 0}
    if not pred or not ref:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "lcs": 0}
    lcs = lcs_length(pred, ref)
    precision = lcs / len(pred)
    recall = lcs / len(ref)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "lcs": lcs}


def exact_match(prediction: str, reference: str) -> bool:
    return " ".join(tokenize(prediction)) == " ".join(tokenize(reference))


def _pick(obj: dict, keys: tuple[str, ...], lineno: int) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def load_jsonl(path: str) -> list[dict]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        records = []
        for lineno, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object, got {type(obj).__name__}")
            pred = _pick(obj, ("prediction", "hypothesis", "candidate"), lineno)
            if not isinstance(pred, str):
                raise ValueError(f"line {lineno}: prediction must be a string")
            refs = _pick(obj, ("references", "reference", "gold"), lineno)
            if isinstance(refs, str):
                refs = [refs]
            if not isinstance(refs, list) or not refs or not all(isinstance(r, str) for r in refs):
                raise ValueError(f"line {lineno}: references must be a non-empty list of strings")
            records.append({"id": obj.get("id"), "prediction": pred, "references": refs})
        return records
    finally:
        if handle is not sys.stdin:
            handle.close()


def analyze(records: list[dict]) -> dict:
    if not records:
        raise ValueError("no records")
    rows = []
    for rec in records:
        best = max((rouge_l(rec["prediction"], r) for r in rec["references"]),
                   key=lambda s: s["f1"])
        rows.append({
            "id": rec["id"],
            "precision": best["precision"],
            "recall": best["recall"],
            "f1": best["f1"],
            "lcs": best["lcs"],
            "exact_match": any(exact_match(rec["prediction"], r) for r in rec["references"]),
        })
    n = len(rows)
    return {
        "schema": SCHEMA,
        "n": n,
        "mean_precision": sum(r["precision"] for r in rows) / n,
        "mean_recall": sum(r["recall"] for r in rows) / n,
        "mean_f1": sum(r["f1"] for r in rows) / n,
        "exact_match_rate": sum(r["exact_match"] for r in rows) / n,
        "records": rows,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="ROUGE-L F1 + exact-match over JSONL")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true", help="emit JSON payload")
    p.add_argument("--min-f1", type=float, default=None, help="exit 2 iff mean F1 below this")
    args = p.parse_args(argv)
    if args.min_f1 is not None and not 0.0 <= args.min_f1 <= 1.0:
        print("--min-f1 must be in [0, 1]", file=sys.stderr)
        return 1
    try:
        result = analyze(load_jsonl(args.input))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n: {result['n']}")
        print(f"mean_f1: {result['mean_f1']:.4f}")
        print(f"mean_precision: {result['mean_precision']:.4f}")
        print(f"mean_recall: {result['mean_recall']:.4f}")
        print(f"exact_match_rate: {result['exact_match_rate']:.4f}")
    if args.min_f1 is not None and result["mean_f1"] < args.min_f1:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
