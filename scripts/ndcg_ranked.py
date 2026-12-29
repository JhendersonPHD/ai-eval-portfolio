#!/usr/bin/env python3
"""Retrieval MRR@k and NDCG@k scorer over flat ranking JSONL.

Input: one record per ranked document, ``{"query_id": <str|int>,
"rank": <1-based int>, "doc_id": <str|int>, "relevance": <grade>}``
(aliases: ``id``/``qid`` for query_id, ``doc`` for doc_id, ``rel``/
``grade`` for relevance). Records are grouped by query_id and sorted
by rank; duplicate (query_id, rank) or duplicate (query_id, doc_id)
are errors. Grades must be finite numbers >= 0. ``--input -`` reads
stdin.

Both metrics truncate at ``--k`` (default 10). MRR@k is the reciprocal
rank of the first grade>0 document within k (0 if none). NDCG@k uses
gain ``2^rel - 1`` (``--gain exp``, default) or linear gain ``rel``
(``--gain linear``) over ``log2(rank + 1)``, normalized by the ideal
DCG from the top-k grades; queries with no positive grades have
nDCG 0. Reports per-query detail plus mean MRR@k / NDCG@k.
``--min-ndcg`` / ``--min-mrr`` exit 2 iff the mean is below the floor.
Deterministic ``--generate perfect|random|noisy|inverted`` builds
synthetic ranked lists over ``--num-queries`` queries (default 50)
with graded relevance. Distinct from mrr_ndcg.py (nested
{ranked, relevance} input, exp gain only). Stdlib only, offline.
Schema ``continuous/ndcg-ranked/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/ndcg-ranked/v1"
_QID_KEYS = ("query_id", "id", "qid")
_DOC_KEYS = ("doc_id", "doc")
_REL_KEYS = ("relevance", "rel", "grade")
_MODES = ("perfect", "random", "noisy", "inverted")
_GAINS = ("exp", "linear")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    groups = {}
    try:
        for lineno, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"line {lineno}: invalid JSON: {e}") from e
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            qid = _pick(obj, _QID_KEYS, lineno)
            if isinstance(qid, bool) or not isinstance(qid, (str, int)):
                raise ValueError(f"line {lineno}: query_id must be str or int, got {qid!r}")
            rank = obj.get("rank")
            if not isinstance(rank, int) or isinstance(rank, bool) or rank < 1:
                raise ValueError(f"line {lineno}: rank must be an int >= 1, got {rank!r}")
            doc = _pick(obj, _DOC_KEYS, lineno)
            if isinstance(doc, bool) or not isinstance(doc, (str, int)):
                raise ValueError(f"line {lineno}: doc_id must be str or int, got {doc!r}")
            rel = _pick(obj, _REL_KEYS, lineno)
            if not isinstance(rel, (int, float)) or isinstance(rel, bool) \
                    or not math.isfinite(rel) or rel < 0:
                raise ValueError(f"line {lineno}: relevance must be a finite number >= 0, got {rel!r}")
            key = str(qid)
            entry = (rank, str(doc), float(rel))
            if key in groups:
                if any(r == rank for r, _, _ in groups[key]):
                    raise ValueError(f"line {lineno}: duplicate rank {rank} for query {key!r}")
                if any(d == str(doc) for _, d, _ in groups[key]):
                    raise ValueError(f"line {lineno}: duplicate doc {doc!r} for query {key!r}")
                groups[key].append(entry)
            else:
                groups[key] = [entry]
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not groups:
        raise ValueError("no rows")
    return {qid: sorted(entries) for qid, entries in groups.items()}


def generate(num_queries, seed, mode, pool_size=20, k=10):
    if num_queries < 1:
        raise ValueError("num_queries must be >= 1")
    rng = random.Random(seed)
    rows = []
    for qi in range(num_queries):
        # Latent relevance: 3 docs grade 2, 3 docs grade 1, rest 0.
        pool = [f"doc{j}" for j in range(pool_size)]
        rng.shuffle(pool)
        grades = {d: 0.0 for d in pool}
        for d in pool[:3]:
            grades[d] = 2.0
        for d in pool[3:6]:
            grades[d] = 1.0
        ranked = sorted(pool, key=lambda d: -grades[d]) if mode == "perfect" else \
            list(reversed(sorted(pool, key=lambda d: -grades[d]))) if mode == "inverted" else \
            rng.sample(pool, len(pool)) if mode == "random" else \
            sorted(pool, key=lambda d: -grades[d] + rng.gauss(0, 1.5))
        for rank, doc in enumerate(ranked[:k], 1):
            rows.append((f"q{qi}", rank, doc, grades[doc]))
    return rows


def _group(rows):
    groups = {}
    for qid, rank, doc, rel in rows:
        groups.setdefault(qid, []).append((rank, doc, rel))
    return {q: sorted(v) for q, v in groups.items()}


def _gain(rel, gain):
    return (2.0 ** rel - 1.0) if gain == "exp" else rel


def _dcg(grades, gain):
    return sum(_gain(g, gain) / math.log2(rank + 1) for rank, g in enumerate(grades, 1))


def score_query(entries, k, gain):
    truncated = entries[:k]
    mrr = 0.0
    for rank, _doc, rel in truncated:
        if rel > 0:
            mrr = 1.0 / rank
            break
    dcg = _dcg([rel for _, _, rel in truncated], gain)
    ideal = sorted((rel for _, _, rel in entries), reverse=True)[:k]
    idcg = _dcg(ideal, gain)
    return {"mrr": mrr, "dcg": dcg, "idcg": idcg, "ndcg": dcg / idcg if idcg else 0.0}


def analyze(groups, k=10, gain="exp"):
    if k < 1:
        raise ValueError("k must be >= 1")
    if gain not in _GAINS:
        raise ValueError(f"gain must be one of {_GAINS}")
    if not groups:
        raise ValueError("no queries")
    detail = []
    for qid in sorted(groups, key=lambda q: (0, q) if q.isdigit() else (1, q)):
        scored = score_query(groups[qid], k, gain)
        detail.append({"query_id": qid, **scored})
    n = len(detail)
    return {
        "schema": SCHEMA, "k": k, "gain": gain, "n_queries": n,
        "mean_mrr": sum(d["mrr"] for d in detail) / n,
        "mean_ndcg": sum(d["ndcg"] for d in detail) / n,
        "queries": detail,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="MRR@k / NDCG@k, flat ranking JSONL")
    p.add_argument("--input", default="-")
    p.add_argument("--generate", type=int, metavar="QUERIES")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", choices=_MODES, default="perfect")
    p.add_argument("--pool-size", type=int, default=20)
    p.add_argument("--k", type=int, default=10)
    p.add_argument("--gain", choices=_GAINS, default="exp")
    p.add_argument("--min-ndcg", type=float, default=None)
    p.add_argument("--min-mrr", type=float, default=None)
    p.add_argument("--emit-jsonl", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode,
                            pool_size=args.pool_size, k=args.k)
            if args.emit_jsonl:
                for qid, rank, doc, rel in rows:
                    print(json.dumps({"query_id": qid, "rank": rank, "doc_id": doc, "relevance": rel}))
                return 0
            groups = {}
            for qid, rank, doc, rel in rows:
                groups.setdefault(qid, []).append((rank, doc, rel))
            groups = {q: sorted(v) for q, v in groups.items()}
        else:
            groups = load_jsonl(args.input)
        result = analyze(groups, k=args.k, gain=args.gain)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"mean_mrr={result['mean_mrr']:.4f} mean_ndcg={result['mean_ndcg']:.4f} "
              f"k={result['k']} gain={result['gain']} n_queries={result['n_queries']}")
    if (args.min_ndcg is not None and result["mean_ndcg"] < args.min_ndcg) or \
       (args.min_mrr is not None and result["mean_mrr"] < args.min_mrr):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
