#!/usr/bin/env python3
"""Token edit-rate (TER) and chrF++ scorer over JSONL hypothesis/reference pairs.

Input: ``{"hypothesis": <str>, "reference": <str>}`` (aliases ``prediction``/
``candidate`` for hypothesis, ``target``/``gold`` for reference;
``--hyp-field``/``--ref-field`` override). TER here is the simplified
word-level edit rate: Levenshtein distance over whitespace tokens divided by
reference token count (no block-shift operation; empty reference is an
error). chrF++ is the character n-gram F-score with beta=2 over char
n-grams of orders 1-6 plus word unigrams/bigrams (the ``++`` extension),
aggregated corpus-wide (micro) over all pairs. ``--max-ter`` exits 2 iff
corpus TER exceeds it; ``--min-chrfpp`` exits 2 iff corpus chrF++ is below
it (scores reported on a 0-100 scale). Schema ``continuous/ter-chrfpp/v1``.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

SCHEMA = "continuous/ter-chrfpp/v1"
_HYP_KEYS = ("hypothesis", "prediction", "candidate")
_REF_KEYS = ("reference", "target", "gold")
_CHAR_ORDERS = range(1, 7)
_WORD_ORDERS = (1, 2)
_BETA = 2.0


def _pick(obj: dict, field: str, aliases: tuple[str, ...], lineno: int) -> str:
    for key in (field, *aliases):
        if key in obj:
            value = obj[key]
            if not isinstance(value, str):
                raise ValueError(f"line {lineno}: {key} must be a string")
            return value
    raise ValueError(f"line {lineno}: missing {field!r} (or {aliases})")


def load_jsonl(path: str, hyp_field: str, ref_field: str) -> list[tuple[str, str]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    pairs: list[tuple[str, str]] = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: record must be an object")
            pairs.append((_pick(obj, hyp_field, _HYP_KEYS, lineno),
                          _pick(obj, ref_field, _REF_KEYS, lineno)))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not pairs:
        raise ValueError("no records found")
    return pairs


def edit_distance(hyp_tokens: list[str], ref_tokens: list[str]) -> int:
    previous = list(range(len(ref_tokens) + 1))
    for i, hyp in enumerate(hyp_tokens, 1):
        current = [i]
        for j, ref in enumerate(ref_tokens, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1,
                               previous[j - 1] + (hyp != ref)))
        previous = current
    return previous[-1]


def ter(hypothesis: str, reference: str) -> float:
    ref_tokens = reference.split()
    if not ref_tokens:
        raise ValueError("reference must contain at least one token")
    return edit_distance(hypothesis.split(), ref_tokens) / len(ref_tokens)


def _ngrams(text: str, order: int) -> Counter:
    return Counter(text[i:i + order] for i in range(len(text) - order + 1)) if len(text) >= order else Counter()


def _feature_counts(text: str) -> Counter:
    counts: Counter = Counter()
    for order in _CHAR_ORDERS:
        counts.update(_ngrams(text, order))
    tokens = text.split()
    for order in _WORD_ORDERS:
        if len(tokens) >= order:
            counts.update(tuple(tokens[i:i + order]) for i in range(len(tokens) - order + 1))
    return counts


def _f_beta(precision: float, recall: float) -> float:
    if precision == 0.0 or recall == 0.0:
        return 0.0
    return (1 + _BETA ** 2) * precision * recall / (_BETA ** 2 * precision + recall)


def chrfpp(hypothesis: str, reference: str) -> float:
    """Single-pair chrF++ on a 0-100 scale."""
    hyp_counts, ref_counts = _feature_counts(hypothesis), _feature_counts(reference)
    if not hyp_counts or not ref_counts:
        return 0.0
    matches = sum(min(count, ref_counts[gram]) for gram, count in hyp_counts.items())
    return 100.0 * _f_beta(matches / sum(hyp_counts.values()), matches / sum(ref_counts.values()))


def analyze(pairs: list[tuple[str, str]]) -> dict:
    if not pairs:
        raise ValueError("no records found")
    per_pair, hyp_total, ref_total, total_edits = [], Counter(), Counter(), 0
    for hyp, ref in pairs:
        ref_tokens = ref.split()
        if not ref_tokens:
            raise ValueError("reference must contain at least one token")
        edits = edit_distance(hyp.split(), ref_tokens)
        total_edits += edits
        per_pair.append({"ter": edits / len(ref_tokens), "chrfpp": chrfpp(hyp, ref),
                         "edits": edits, "ref_tokens": len(ref_tokens)})
        hyp_total.update(_feature_counts(hyp))
        ref_total.update(_feature_counts(ref))
    matches = sum(min(count, ref_total[gram]) for gram, count in hyp_total.items())
    corpus_chrfpp = 0.0
    if hyp_total and ref_total:
        corpus_chrfpp = 100.0 * _f_beta(matches / sum(hyp_total.values()),
                                        matches / sum(ref_total.values()))
    return {
        "schema": SCHEMA, "pairs": len(pairs),
        "mean_ter": sum(p["ter"] for p in per_pair) / len(per_pair),
        "corpus_ter": total_edits / sum(p["ref_tokens"] for p in per_pair),
        "corpus_chrfpp": corpus_chrfpp,
        "per_pair": per_pair,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="TER and chrF++ scorer over JSONL hypothesis/reference pairs")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--hyp-field", default="hypothesis")
    p.add_argument("--ref-field", default="reference")
    p.add_argument("--max-ter", type=float, default=None, help="exit 2 iff corpus TER > threshold")
    p.add_argument("--min-chrfpp", type=float, default=None, help="exit 2 iff corpus chrF++ (0-100) < threshold")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input, args.hyp_field, args.ref_field))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"corpus_ter={result['corpus_ter']:.4f} mean_ter={result['mean_ter']:.4f} "
              f"corpus_chrfpp={result['corpus_chrfpp']:.4f} pairs={result['pairs']}")
    if args.max_ter is not None and result["corpus_ter"] > args.max_ter:
        return 2
    if args.min_chrfpp is not None and result["corpus_chrfpp"] < args.min_chrfpp:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
