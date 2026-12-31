#!/usr/bin/env python3
"""Synthetic retrieval nDCG@k / MRR@k evaluator.

Generates seeded queries: each query gets a corpus of docs with latent
relevance grades (0-3), then a ranker mode orders them: perfect (grade
descending), random, noisy (grade + Gaussian noise), inverted (grade
ascending). Scored with mrr_ndcg.analyze. Same seed => same grades and
noise draws, so modes are directly comparable.
Schema ``continuous/ndcg-synth/v1``.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import mrr_ndcg as mn  # noqa: E402

SCHEMA = "continuous/ndcg-synth/v1"
_MODES = ("perfect", "random", "noisy", "inverted")


def generate(n_queries: int, corpus_size: int, seed: int, mode: str,
             noise: float = 1.0) -> list[tuple[str, list[str], dict[str, float]]]:
    if n_queries < 1 or corpus_size < 2:
        raise ValueError("need n_queries >= 1 and corpus_size >= 2")
    if mode not in _MODES:
        raise ValueError(f"mode must be one of {list(_MODES)}")
    if noise < 0:
        raise ValueError("noise must be >= 0")
    rng = random.Random(seed)
    records = []
    for qi in range(n_queries):
        docs = [f"d{qi}-{j}" for j in range(corpus_size)]
        relevance = {}
        for doc in docs:
            # ~40% relevant, grades 1-3 weighted toward 1.
            if rng.random() < 0.4:
                relevance[doc] = float(rng.choices([1, 2, 3], weights=[5, 3, 1])[0])
        if not relevance:  # guarantee at least one relevant doc per query
            relevance[docs[0]] = 1.0
        if mode == "perfect":
            ranked = sorted(docs, key=lambda d: (-relevance.get(d, 0.0), d))
        elif mode == "inverted":
            ranked = sorted(docs, key=lambda d: (relevance.get(d, 0.0), d))
        elif mode == "random":
            ranked = docs[:]
            rng.shuffle(ranked)
        else:  # noisy: rank by grade + Gaussian noise
            ranked = sorted(docs, key=lambda d: -(relevance.get(d, 0.0) + rng.gauss(0, noise)))
        records.append((f"q{qi}", ranked, relevance))
    return records


def evaluate(records: list[tuple[str, list[str], dict[str, float]]], k: int = 10) -> dict:
    result = mn.analyze(records, k)
    return {"schema": SCHEMA, "n_queries": result["n_queries"], "k": k,
            "mean_ndcg": result["mean_ndcg"], "mean_mrr": result["mean_mrr"]}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Seeded synthetic retrieval nDCG@k / MRR@k evaluator")
    p.add_argument("--mode", choices=list(_MODES), default="noisy")
    p.add_argument("--queries", type=int, default=100)
    p.add_argument("--corpus-size", type=int, default=20)
    p.add_argument("--k", type=int, default=10)
    p.add_argument("--noise", type=float, default=1.0, help="Gaussian noise scale for noisy mode")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--emit-jsonl", help="also write generated rows to this path")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        records = generate(args.queries, args.corpus_size, args.seed, args.mode, args.noise)
        result = evaluate(records, args.k)
    except ValueError as exc:
        print(f"ndcg-synth: {exc}", file=sys.stderr)
        return 1
    result["mode"] = args.mode
    result["seed"] = args.seed
    if args.emit_jsonl:
        Path(args.emit_jsonl).write_text(
            "".join(json.dumps({"query_id": q, "ranked": ranked, "relevance": rel}) + "\n"
                    for q, ranked, rel in records), encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"mode: {args.mode}  seed: {args.seed}  queries: {result['n_queries']}  k: {result['k']}")
        print(f"mean_ndcg: {result['mean_ndcg']:.6f}  mean_mrr: {result['mean_mrr']:.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
