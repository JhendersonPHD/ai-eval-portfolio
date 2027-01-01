#!/usr/bin/env python3
"""Sliced NDCG@k and MRR by query difficulty.

Pure Python, stdlib only. Input is JSONL (or a JSON list / ``{"queries":
...}`` wrapper), one query per line, with the system's ranked results in
order::

    {"query_id": "q1", "difficulty": "hard",
     "ranked": [{"doc_id": "d9", "relevance": 2}, {"doc_id": "d1", "relevance": 0}]}

``ranked``/``results`` alias; per-result relevance aliases ``relevance`` /
``rel`` / ``gain`` / ``label`` (number >= 0; missing difficulty ->
``"unspecified"`` slice). NDCG@k uses gain ``2^rel - 1`` and discount
``1 / log2(rank + 1)``; IDCG sorts all relevances descending. A query with
IDCG == 0 (no relevant docs) gets ``ndcg: null``, is excluded from slice
means, and is counted in ``n_unscored``. MRR is ``1 / rank`` of the first
relevant (rel > 0) result, else 0, over ALL queries in the slice.

Reports overall plus one slice per difficulty value (sorted), each with
``n_queries``, ``n_scored``, ``mean_ndcg``, ``mean_mrr``. Schema
``l3-portfolio/ndcg-slice/v1``. ``--k`` (default 10) must be >= 1.
``--out`` writes the JSON report (stdout default). Exit 0 ok, 2 bad input.
"""
import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/ndcg-slice/v1"
_RANKED_KEYS = ("ranked", "results")
_REL_KEYS = ("relevance", "rel", "gain", "label")


def parse_queries(data):
    """Normalize JSONL text or parsed JSON into query dicts."""
    if isinstance(data, str):
        items = []
        for lineno, line in enumerate(data.splitlines(), 1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: bad JSON: {exc}") from exc
    elif isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("queries"), list):
        items = data["queries"]
    else:
        raise ValueError("expected JSONL, a list, or {\"queries\": [...]}")
    queries = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"query {index}: expected an object")
        ranked = next((item[k] for k in _RANKED_KEYS if isinstance(item.get(k), list)), None)
        if ranked is None:
            raise ValueError(f"query {index}: need a \"ranked\" list")
        relevances = []
        for rank, result in enumerate(ranked, 1):
            if not isinstance(result, dict):
                raise ValueError(f"query {index} rank {rank}: expected an object")
            rel = next((result[k] for k in _REL_KEYS if isinstance(result.get(k), (int, float))
                        and not isinstance(result.get(k), bool)), None)
            if rel is None or rel < 0:
                raise ValueError(f"query {index} rank {rank}: relevance must be a number >= 0")
            relevances.append(float(rel))
        difficulty = item.get("difficulty", "unspecified")
        if not isinstance(difficulty, str) or not difficulty.strip():
            raise ValueError(f"query {index}: difficulty must be a non-empty string")
        queries.append({"query_id": item.get("query_id", f"q{index}"),
                        "difficulty": difficulty, "relevances": relevances})
    if not queries:
        raise ValueError("need at least 1 query")
    return queries


def _dcg(relevances, k):
    return sum((2 ** rel - 1) / math.log2(rank + 1)
               for rank, rel in enumerate(relevances[:k], 1))


def score_query(relevances, k):
    """Return (ndcg, mrr); ndcg None when IDCG == 0."""
    idcg = _dcg(sorted(relevances, reverse=True), k)
    ndcg = None if idcg == 0 else _dcg(relevances, k) / idcg
    mrr = next((1 / rank for rank, rel in enumerate(relevances, 1) if rel > 0), 0.0)
    return ndcg, mrr


def _aggregate(rows):
    scored = [row["ndcg"] for row in rows if row["ndcg"] is not None]
    return {
        "n_queries": len(rows),
        "n_scored": len(scored),
        "n_unscored": len(rows) - len(scored),
        "mean_ndcg": (sum(scored) / len(scored)) if scored else None,
        "mean_mrr": sum(row["mrr"] for row in rows) / len(rows) if rows else None,
    }


def build_report(queries, k=10):
    per_query = []
    for query in queries:
        ndcg, mrr = score_query(query["relevances"], k)
        per_query.append({"query_id": query["query_id"], "difficulty": query["difficulty"],
                          "ndcg": ndcg, "mrr": mrr})
    slices = {}
    for difficulty in sorted({row["difficulty"] for row in per_query}):
        slices[difficulty] = _aggregate([row for row in per_query
                                         if row["difficulty"] == difficulty])
    return {"schema": SCHEMA, "k": k, "n_queries": len(per_query),
            "overall": _aggregate(per_query), "slices": slices,
            "per_query": per_query}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL or JSON file of ranked queries")
    ap.add_argument("--k", type=int, default=10, help="cutoff for NDCG@k (default 10)")
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    if args.k < 1:
        print("ndcg_slice_cli: --k must be >= 1", file=sys.stderr)
        return 2
    try:
        text = Path(args.input).read_text(encoding="utf-8")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = text  # JSONL
        queries = parse_queries(data)
    except (OSError, ValueError) as exc:
        print(f"ndcg_slice_cli: {exc}", file=sys.stderr)
        return 2
    report = build_report(queries, args.k)
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
