#!/usr/bin/env python3
"""Paired retrieval MRR@k / recall@k significance comparator over JSONL runs.

One record per query: ``{"query_id": <str|int>, "a": {...}, "b": {...}}``
(``id`` alias for query_id). Each system object is
``{"ranked": [...], "gold": [...]}`` (aliases ``rankings``/``results`` for
ranked, ``relevance`` for gold; gold may be a list of relevant doc ids or a
``{doc_id: grade}`` dict, grade > 0 counts as relevant). Doc ids are str or
int, coerced to str; duplicate ranked ids are an error; gold must be
non-empty. Metrics truncate at ``--k`` (default 10): MRR@k is the reciprocal
rank of the first relevant doc within k (0 if none); recall@k is the
fraction of gold docs in the top k. Paired diffs are ``b - a`` per query.
Significance uses the exact two-sided sign test on non-zero MRR diffs.
``--min-mrr-diff`` / ``--min-recall-diff`` exit 2 iff the respective mean
diff is below the threshold; ``--alpha`` exits 2 iff sign-test p >= alpha.
Schema ``continuous/mrr-recall-compare/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/mrr-recall-compare/v1"


def _pick(obj: dict, keys: tuple[str, ...], lineno: int, where: str) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"line {lineno}: {where} missing one of {keys}")


def _doc_id(value: object, lineno: int, field: str) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError(f"line {lineno}: {field} entries must be str or int")
    doc = str(value).strip()
    if not doc:
        raise ValueError(f"line {lineno}: {field} entries must not be blank")
    return doc


def _ranked(value: object, lineno: int, where: str) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"line {lineno}: {where} ranked must be a list")
    docs = [_doc_id(item, lineno, f"{where} ranked") for item in value]
    if len(set(docs)) != len(docs):
        raise ValueError(f"line {lineno}: {where} ranked has duplicate doc ids")
    return docs


def _gold(value: object, lineno: int, where: str) -> set[str]:
    if isinstance(value, list):
        gold = {_doc_id(item, lineno, f"{where} gold") for item in value}
    elif isinstance(value, dict):
        gold = set()
        for key, grade in value.items():
            if isinstance(grade, bool) or not isinstance(grade, (int, float)) or not math.isfinite(grade) or grade < 0:
                raise ValueError(f"line {lineno}: {where} grade for {key!r} must be a finite number >= 0")
            if grade > 0:
                gold.add(str(key))
    else:
        raise ValueError(f"line {lineno}: {where} gold must be a list or dict")
    if not gold:
        raise ValueError(f"line {lineno}: {where} gold must be non-empty")
    return gold


def _system(obj: object, lineno: int, name: str) -> tuple[list[str], set[str]]:
    if not isinstance(obj, dict):
        raise ValueError(f"line {lineno}: {name!r} must be an object")
    return (_ranked(_pick(obj, ("ranked", "rankings", "results"), lineno, name), lineno, name),
            _gold(_pick(obj, ("gold", "relevance"), lineno, name), lineno, name))


def load_jsonl(path: str) -> list[tuple[str, tuple[list[str], set[str]], tuple[list[str], set[str]]]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    records = []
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
            qid = _pick(obj, ("query_id", "id"), lineno, "record")
            if isinstance(qid, bool) or not isinstance(qid, (str, int)) or str(qid).strip() == "":
                raise ValueError(f"line {lineno}: query_id must be a non-empty str or int")
            records.append((str(qid), _system(_pick(obj, ("a",), lineno, "record"), lineno, "a"),
                            _system(_pick(obj, ("b",), lineno, "record"), lineno, "b")))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not records:
        raise ValueError("no records found")
    return records


def mrr_at_k(ranked: list[str], gold: set[str], k: int) -> float:
    for rank, doc in enumerate(ranked[:k], 1):
        if doc in gold:
            return 1.0 / rank
    return 0.0


def recall_at_k(ranked: list[str], gold: set[str], k: int) -> float:
    return len(set(ranked[:k]) & gold) / len(gold)


def _sign_test_p(positive: int, negative: int) -> float:
    n = positive + negative
    if n == 0:
        return 1.0
    cdf_low = sum(math.comb(n, i) for i in range(positive + 1)) / 2 ** n
    cdf_high = sum(math.comb(n, i) for i in range(positive, n + 1)) / 2 ** n
    return min(1.0, 2 * min(cdf_low, cdf_high))


def analyze(records, k: int) -> dict:
    if not records:
        raise ValueError("no records found")
    if not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer")
    per_query = []
    for qid, a, b in records:
        entry = {"query_id": qid,
                 "a": {"mrr": mrr_at_k(a[0], a[1], k), "recall": recall_at_k(a[0], a[1], k)},
                 "b": {"mrr": mrr_at_k(b[0], b[1], k), "recall": recall_at_k(b[0], b[1], k)}}
        entry["mrr_diff"] = entry["b"]["mrr"] - entry["a"]["mrr"]
        entry["recall_diff"] = entry["b"]["recall"] - entry["a"]["recall"]
        per_query.append(entry)
    n = len(per_query)
    mean = lambda key: sum(key(p) for p in per_query) / n  # noqa: E731
    positive = sum(1 for p in per_query if p["mrr_diff"] > 0)
    negative = sum(1 for p in per_query if p["mrr_diff"] < 0)
    return {
        "schema": SCHEMA, "k": k, "queries": n,
        "mean_mrr_a": mean(lambda p: p["a"]["mrr"]), "mean_mrr_b": mean(lambda p: p["b"]["mrr"]),
        "mean_recall_a": mean(lambda p: p["a"]["recall"]), "mean_recall_b": mean(lambda p: p["b"]["recall"]),
        "mean_mrr_diff": mean(lambda p: p["mrr_diff"]), "mean_recall_diff": mean(lambda p: p["recall_diff"]),
        "sign_test": {"n_nonzero": positive + negative, "n_positive": positive,
                      "n_negative": negative, "p_value": _sign_test_p(positive, negative)},
        "per_query": per_query,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Paired MRR@k / recall@k significance comparator over JSONL runs")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--k", type=int, default=10)
    p.add_argument("--min-mrr-diff", type=float, default=None, help="exit 2 iff mean MRR diff < threshold")
    p.add_argument("--min-recall-diff", type=float, default=None, help="exit 2 iff mean recall diff < threshold")
    p.add_argument("--alpha", type=float, default=None, help="exit 2 iff sign-test p >= alpha")
    args = p.parse_args(argv)
    if args.k < 1 or (args.alpha is not None and not 0.0 < args.alpha <= 1.0):
        print("error: k must be >= 1 and alpha in (0, 1]", file=sys.stderr)
        return 1
    try:
        result = analyze(load_jsonl(args.input), args.k)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"k={args.k} queries={result['queries']} mrr_a={result['mean_mrr_a']:.4f} "
              f"mrr_b={result['mean_mrr_b']:.4f} mrr_diff={result['mean_mrr_diff']:.4f} "
              f"recall_a={result['mean_recall_a']:.4f} recall_b={result['mean_recall_b']:.4f} "
              f"sign_p={result['sign_test']['p_value']:.4f}")
    if args.min_mrr_diff is not None and result["mean_mrr_diff"] < args.min_mrr_diff:
        return 2
    if args.min_recall_diff is not None and result["mean_recall_diff"] < args.min_recall_diff:
        return 2
    if args.alpha is not None and result["sign_test"]["p_value"] >= args.alpha:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
