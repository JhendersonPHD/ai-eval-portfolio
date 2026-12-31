#!/usr/bin/env python3
"""Near-duplicate prompt detector over benchmark-suite JSONL.

Input JSONL, one record per prompt:
  {"id": str, "prompt": str}  (fallbacks: "text", "input", "question")

Similarity is Jaccard over lowercase alphanumeric word sets
(``[a-z0-9]+`` tokens, duplicates collapsed). Pairs at or above
--threshold (default 0.80) are flagged; exact normalized-text duplicates
always score 1.0. Records without a prompt are skipped (counted).

Output: total/usable/skipped, unique normalized prompts, pair count,
flagged count, max similarity, and flagged pairs sorted by similarity
descending (then id_a, id_b). Exit 1 on missing file; exit 2 when
--fail-on-dup and at least one pair is flagged; else 0.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "continuous/prompt-near-dup/v1"
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def normalize(text: str) -> str:
    return " ".join(_TOKEN_RE.findall(text.lower()))


def token_set(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _prompt(record: dict) -> str | None:
    for key in ("prompt", "text", "input", "question"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None


def score(records: list[dict], threshold: float = 0.80) -> dict:
    usable = []
    for idx, record in enumerate(records):
        text = _prompt(record)
        if text is not None:
            usable.append({"id": str(record.get("id", f"idx:{idx}")),
                           "tokens": token_set(text),
                           "normalized": normalize(text)})
    pairs = []
    for i in range(len(usable)):
        for j in range(i + 1, len(usable)):
            sim = jaccard(usable[i]["tokens"], usable[j]["tokens"])
            if sim >= threshold:
                pairs.append({"id_a": usable[i]["id"], "id_b": usable[j]["id"],
                              "similarity": sim})
    pairs.sort(key=lambda p: (-p["similarity"], p["id_a"], p["id_b"]))
    return {
        "schema": SCHEMA,
        "total": len(records),
        "usable": len(usable),
        "skipped": len(records) - len(usable),
        "unique_normalized": len({u["normalized"] for u in usable}),
        "n_pairs": len(usable) * (len(usable) - 1) // 2,
        "n_flagged": len(pairs),
        "max_similarity": max((p["similarity"] for p in pairs), default=0.0),
        "threshold": threshold,
        "pairs": pairs,
    }


def load_records(path: Path) -> list[dict]:
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Flag near-duplicate prompts by Jaccard similarity")
    p.add_argument("--input", required=True, help="benchmark suite JSONL")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--threshold", type=float, default=0.80,
                   help="flag pairs with Jaccard >= threshold (default 0.80)")
    p.add_argument("--fail-on-dup", action="store_true", help="exit 2 when any pair flagged")
    args = p.parse_args(argv)
    path = Path(args.input)
    if not path.is_file():
        print(f"missing file: {path}", file=sys.stderr)
        return 1
    result = score(load_records(path), threshold=args.threshold)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"total: {result['total']}  usable: {result['usable']}  skipped: {result['skipped']}")
        print(f"unique_normalized: {result['unique_normalized']}  n_pairs: {result['n_pairs']}")
        print(f"n_flagged: {result['n_flagged']}  max_similarity: {result['max_similarity']:.4f}")
        for pair in result["pairs"]:
            print(f"  {pair['id_a']} ~ {pair['id_b']}: {pair['similarity']:.4f}")
    if args.fail_on_dup and result["n_flagged"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
