#!/usr/bin/env python3
"""N-gram train/eval contamination detector (one document per line).

Builds the set of n-grams (default 8, the classic benchmark-overlap
window) from the train file, then scores each eval document by the
fraction of its n-grams seen in train. Docs shorter than n contribute
0 n-grams (fraction 0.0). Tokenization: lowercase word tokens
``[^\\W_]+`` (same as prompt_diff_metrics). A doc is flagged when its
fraction >= --threshold (default 0.5); exit 2 iff any flagged.

Stdlib only, offline, clockless. Schema ``continuous/ngram-contamination/v1``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "continuous/ngram-contamination/v1"
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def ngrams(tokens: list[str], n: int) -> set[tuple[str, ...]]:
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)} if len(tokens) >= n else set()


def load_docs(path: str) -> list[str]:
    text = Path(path).read_text(encoding="utf-8")
    docs = [line for line in text.splitlines() if line.strip()]
    if not docs:
        raise ValueError(f"{path}: no non-empty lines")
    return docs


def analyze(train_docs: list[str], eval_docs: list[str], n: int = 8, threshold: float = 0.5) -> dict:
    if n < 1:
        raise ValueError("ngram size must be >= 1")
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be in [0, 1]")
    if not train_docs or not eval_docs:
        raise ValueError("train and eval need at least one document")
    train_ngrams: set[tuple[str, ...]] = set()
    for doc in train_docs:
        train_ngrams |= ngrams(tokenize(doc), n)
    docs = []
    total_ngrams = matched_ngrams = 0
    for idx, doc in enumerate(eval_docs):
        grams = ngrams(tokenize(doc), n)
        matched = len(grams & train_ngrams)
        fraction = matched / len(grams) if grams else 0.0
        total_ngrams += len(grams)
        matched_ngrams += matched
        docs.append({"index": idx, "ngrams": len(grams), "matched": matched,
                     "fraction": fraction, "flagged": fraction >= threshold})
    return {"ngram": n, "threshold": threshold, "n_train_docs": len(train_docs),
            "n_eval_docs": len(eval_docs), "n_train_ngrams": len(train_ngrams),
            "total_eval_ngrams": total_ngrams, "matched_eval_ngrams": matched_ngrams,
            "contamination": matched_ngrams / total_ngrams if total_ngrams else 0.0,
            "n_flagged": sum(1 for d in docs if d["flagged"]),
            "n_any_match": sum(1 for d in docs if d["matched"] > 0),
            "docs": docs}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="N-gram train/eval contamination detector")
    p.add_argument("--train", required=True, help="train file, one document per line")
    p.add_argument("--eval", required=True, help="eval file, one document per line")
    p.add_argument("--ngram", type=int, default=8, help="n-gram size (default 8)")
    p.add_argument("--threshold", type=float, default=0.5,
                   help="flag fraction >= threshold (default 0.5)")
    p.add_argument("--json", action="store_true", help="emit JSON payload")
    args = p.parse_args(argv)
    try:
        result = analyze(load_docs(args.train), load_docs(args.eval), args.ngram, args.threshold)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"schema": SCHEMA, **result}, indent=2, sort_keys=True))
    else:
        print(f"ngram={result['ngram']} threshold={result['threshold']} "
              f"train_docs={result['n_train_docs']} eval_docs={result['n_eval_docs']}")
        print(f"contamination: {result['contamination']:.4f} "
              f"({result['matched_eval_ngrams']}/{result['total_eval_ngrams']} n-grams) "
              f"flagged={result['n_flagged']} any_match={result['n_any_match']}")
        for d in result["docs"]:
            if d["flagged"]:
                print(f"  FLAGGED eval[{d['index']}]: {d['matched']}/{d['ngrams']} "
                      f"fraction={d['fraction']:.4f}")
    return 2 if result["n_flagged"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
