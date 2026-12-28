#!/usr/bin/env python3
"""Retrieval MRR@k and nDCG@k evaluator over JSONL query relevance sets.

Input: one record per query, ``{"query_id": <str|int>, "ranked": [...],
"relevance": {doc_id: grade}}`` (aliases ``id`` for query_id,
``rankings``/``results`` for ranked, ``gold`` for relevance). ``gold``
may also be a list of relevant doc ids (grade 1). Ranked entries are
doc ids (str or int, coerced to str); duplicate ranked ids are an error.
Grades must be finite numbers >= 0. ``--input -`` reads stdin.

Both metrics are truncated at ``--k`` (default 10): MRR@k is the
reciprocal rank of the first grade>0 document within k (0 if none);
nDCG@k uses gain ``2^rel - 1`` over ``log2(rank + 1)`` normalized by
the ideal DCG from the top-k grades. Queries with no positive grades
have nDCG 0. ``--min-ndcg`` sets a floor on mean nDCG@k: exit 2 iff
below it. Stdlib only, offline, clockless. Schema ``continuous/mrr-ndcg/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/mrr-ndcg/v1"


def _pick(obj: dict, keys: tuple[str, ...], lineno: int) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _doc_id(value: object, lineno: int, field: str) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError(f"line {lineno}: {field} entries must be str or int")
    doc = str(value).strip()
    if not doc:
        raise ValueError(f"line {lineno}: {field} entries must not be blank")
    return doc


def _relevance(value: object, lineno: int) -> dict[str, float]:
    if isinstance(value, list):
        return {_doc_id(item, lineno, "gold"): 1.0 for item in value}
    if not isinstance(value, dict):
        raise ValueError(f"line {lineno}: relevance must be a dict or list")
    grades: dict[str, float] = {}
    for key, grade in value.items():
        if isinstance(grade, bool) or not isinstance(grade, (int, float)) or not math.isfinite(grade) or grade < 0:
            raise ValueError(f"line {lineno}: grade for {key!r} must be a finite number >= 0")
        grades[str(key)] = float(grade)
    return grades


def load_jsonl(path: str) -> list[tuple[str, list[str], dict[str, float]]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    records: list[tuple[str, list[str], dict[str, float]]] = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            query_id = _doc_id(_pick(obj, ("query_id", "id", "qid"), lineno), lineno, "query_id")
            raw_ranked = _pick(obj, ("ranked", "rankings", "results"), lineno)
            if not isinstance(raw_ranked, list):
                raise ValueError(f"line {lineno}: ranked must be a list")
            ranked = [_doc_id(item, lineno, "ranked") for item in raw_ranked]
            if len(set(ranked)) != len(ranked):
                raise ValueError(f"line {lineno}: duplicate doc ids in ranked list")
            records.append((query_id, ranked,
                            _relevance(_pick(obj, ("relevance", "gold", "qrels"), lineno), lineno)))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not records:
        raise ValueError("no records found")
    return records


def _dcg(grades: list[float]) -> float:
    return sum((2.0 ** grade - 1.0) / math.log2(rank + 2) for rank, grade in enumerate(grades))


def score_query(ranked: list[str], relevance: dict[str, float], k: int) -> dict:
    truncated = ranked[:k]
    grades = [relevance.get(doc, 0.0) for doc in truncated]
    mrr = next((1.0 / (rank + 1) for rank, grade in enumerate(grades) if grade > 0), 0.0)
    ideal = sorted(relevance.values(), reverse=True)[:k]
    idcg = _dcg(ideal)
    dcg = _dcg(grades)
    return {"mrr": mrr, "dcg": dcg, "idcg": idcg, "ndcg": dcg / idcg if idcg > 0 else 0.0}


def analyze(records: list[tuple[str, list[str], dict[str, float]]], k: int = 10) -> dict:
    if k < 1:
        raise ValueError("--k must be >= 1")
    if not records:
        raise ValueError("no records found")
    per_query = []
    for query_id, ranked, relevance in records:
        per_query.append({"query_id": query_id, **score_query(ranked, relevance, k)})
    return {"schema": SCHEMA, "k": k, "n_queries": len(records),
            "mean_mrr": sum(q["mrr"] for q in per_query) / len(per_query),
            "mean_ndcg": sum(q["ndcg"] for q in per_query) / len(per_query),
            "per_query": per_query}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="MRR@k and nDCG@k over JSONL query relevance sets")
    p.add_argument("--input", required=True, help="JSONL {ranked, relevance} (or - for stdin)")
    p.add_argument("--k", type=int, default=10)
    p.add_argument("--min-ndcg", type=float, default=None, help="exit 2 iff mean nDCG@k < floor")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input), k=args.k)
    except (ValueError, OSError) as exc:
        print(f"mrr_ndcg: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n_queries']} k={result['k']} mean_mrr={result['mean_mrr']:.4f} "
              f"mean_ndcg={result['mean_ndcg']:.4f}")
    if args.min_ndcg is not None and result["mean_ndcg"] < args.min_ndcg:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
