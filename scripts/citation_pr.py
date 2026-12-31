#!/usr/bin/env python3
"""RAG citation precision/recall scorer over answer-source JSONL.

Input: one record per answer, ``{"cited": ["s1", ...], "supporting": ["s1", ...]}``
(aliases: citations/predicted_sources for cited;
gold/relevant_sources/ground_truth for supporting; a bare string counts as a
one-element set). Per answer, precision = |cited ∩ supporting| / |cited| and
recall = |cited ∩ supporting| / |supporting|, with zero-division => 0.0 except
both-empty, which is perfect (1.0). Reports micro (pooled TP/FP/FN) and macro
(mean per-answer) precision/recall/F1. ``--min-f1`` exits 2 iff micro F1 is
below it. ``--generate N --seed S --mode good|noisy|missing`` builds
deterministic synthetic answers from a 10-source pool; ``--emit-jsonl``
prints them. Schema ``continuous/citation-pr/v1``.
"""
from __future__ import annotations

import argparse
import json
import random
import sys

SCHEMA = "continuous/citation-pr/v1"
_CITED_KEYS = ("cited", "citations", "predicted_sources")
_GOLD_KEYS = ("supporting", "gold", "relevant_sources", "ground_truth")
_MODES = {"good": (0.1, 0.5), "noisy": (0.4, 2.0), "missing": (0.8, 0.0)}


def _id_set(value: object, lineno: int, field: str) -> set[str]:
    if isinstance(value, str):
        return {value} if value.strip() else set()
    if isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value):
        return set(value)
    raise ValueError(f"line {lineno}: {field} must be a string or list of strings, got {value!r}")


def load_jsonl(path: str) -> list[tuple[set[str], set[str]]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        records = []
        for lineno, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            cited = next((obj[k] for k in _CITED_KEYS if k in obj), None)
            gold = next((obj[k] for k in _GOLD_KEYS if k in obj), None)
            if cited is None or gold is None:
                raise ValueError(f"line {lineno}: missing cited and/or supporting")
            records.append((_id_set(cited, lineno, "cited"), _id_set(gold, lineno, "supporting")))
        if not records:
            raise ValueError("no records")
        return records
    finally:
        if path != "-":
            handle.close()


def generate(n: int, seed: int, mode: str) -> list[tuple[set[str], set[str]]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"unknown mode {mode!r}")
    drop_p, add_mean = _MODES[mode]
    rng = random.Random(seed)
    pool = [f"s{i}" for i in range(10)]
    records = []
    for _ in range(n):
        supporting = set(rng.sample(pool, rng.randint(1, 4)))
        cited = {s for s in supporting if rng.random() >= drop_p}
        distractors = [s for s in pool if s not in supporting]
        rng.shuffle(distractors)
        cited.update(distractors[:rng.randint(0, max(1, round(add_mean)))])
        records.append((cited, supporting))
    return records


def _prf(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def analyze(records: list[tuple[set[str], set[str]]]) -> dict:
    if not records:
        raise ValueError("no records")
    per_answer = []
    tp = fp = fn = 0
    for cited, supporting in records:
        hits = len(cited & supporting)
        tp += hits
        fp += len(cited) - hits
        fn += len(supporting) - hits
        if not cited and not supporting:
            per_answer.append({"precision": 1.0, "recall": 1.0, "f1": 1.0,
                               "n_cited": 0, "n_supporting": 0, "hits": 0})
        else:
            per_answer.append({**_prf(hits, len(cited) - hits, len(supporting) - hits),
                               "n_cited": len(cited), "n_supporting": len(supporting), "hits": hits})
    macro = {k: sum(a[k] for a in per_answer) / len(per_answer) for k in ("precision", "recall", "f1")}
    return {"schema": SCHEMA, "n_answers": len(records), "micro": {**_prf(tp, fp, fn), "tp": tp, "fp": fp, "fn": fn},
            "macro": macro, "n_no_citations": sum(1 for c, _ in records if not c),
            "n_no_supporting": sum(1 for _, s in records if not s), "per_answer": per_answer}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="RAG citation precision/recall over answer-source JSONL")
    p.add_argument("--input", default=None, help="JSONL {cited, supporting} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic answers")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="good", choices=sorted(_MODES))
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--min-f1", type=float, default=None, help="exit 2 iff micro F1 below this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            records = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for cited, supporting in records:
                    print(json.dumps({"cited": sorted(cited), "supporting": sorted(supporting)}))
                return 0
        elif args.input:
            records = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(records)
    except (OSError, ValueError) as exc:
        print(f"citation-pr: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        m = result["micro"]
        print(f"n_answers={result['n_answers']} micro precision={m['precision']:.4f} recall={m['recall']:.4f} "
              f"f1={m['f1']:.4f} (tp={m['tp']} fp={m['fp']} fn={m['fn']}) "
              f"macro f1={result['macro']['f1']:.4f}")
    if args.min_f1 is not None and result["micro"]["f1"] < args.min_f1:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
