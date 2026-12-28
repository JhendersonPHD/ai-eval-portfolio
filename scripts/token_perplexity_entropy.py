#!/usr/bin/env python3
"""Token log-prob perplexity and entropy summary over JSONL outputs.

Input: one JSON object per line, either

  {"id": "r1", "logprobs": [-0.69, -1.39], "entropies": [0.5, 1.2]}
  {"id": "r1", "tokens": [{"logprob": -0.69, "entropy": 0.5}, ...]}

Aliases: ``log_probs`` / ``token_logprobs`` for the log-prob list,
``entropy`` for the entropy list. Entropy is optional and, when present,
must be parallel to the log-prob list. Perplexity is
``exp(-mean(logprob))``; aggregate perplexity is token-weighted
(``exp(-total_nll / total_tokens)``), not a mean of per-record values.
Schema: ``continuous/token-perplexity-entropy/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "continuous/token-perplexity-entropy/v1"
_LOGPROB_KEYS = ("logprobs", "log_probs", "token_logprobs")
_ENTROPY_KEYS = ("entropies", "entropy")


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _extract(obj: dict, lineno: int) -> tuple[str, list[float], list[float] | None]:
    if not isinstance(obj, dict):
        raise ValueError(f"line {lineno}: expected JSON object")
    if "tokens" in obj:
        tokens = obj["tokens"]
        if not isinstance(tokens, list) or not tokens:
            raise ValueError(f"line {lineno}: 'tokens' must be a non-empty list")
        logprobs: list[float] = []
        entropies: list[float] = []
        has_entropy = False
        for tok in tokens:
            if not isinstance(tok, dict) or "logprob" not in tok:
                raise ValueError(f"line {lineno}: each token needs a 'logprob'")
            if not _is_number(tok["logprob"]):
                raise ValueError(f"line {lineno}: logprob must be a finite number")
            logprobs.append(float(tok["logprob"]))
            if "entropy" in tok:
                has_entropy = True
                if not _is_number(tok["entropy"]):
                    raise ValueError(f"line {lineno}: entropy must be a finite number")
                entropies.append(float(tok["entropy"]))
            elif has_entropy:
                raise ValueError(f"line {lineno}: entropy present on some tokens only")
        return str(obj.get("id", f"record-{lineno}")), logprobs, entropies if has_entropy else None
    raw = next((obj[k] for k in _LOGPROB_KEYS if k in obj), None)
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"line {lineno}: missing non-empty one of {_LOGPROB_KEYS}")
    if not all(_is_number(v) for v in raw):
        raise ValueError(f"line {lineno}: logprobs must be finite numbers")
    logprobs = [float(v) for v in raw]
    entropies = None
    raw_ent = next((obj[k] for k in _ENTROPY_KEYS if k in obj), None)
    if raw_ent is not None:
        if not isinstance(raw_ent, list) or len(raw_ent) != len(logprobs) or not all(_is_number(v) for v in raw_ent):
            raise ValueError(f"line {lineno}: entropy must be parallel to logprobs")
        entropies = [float(v) for v in raw_ent]
    return str(obj.get("id", f"record-{lineno}")), logprobs, entropies


def load_jsonl(path: str) -> list[tuple[str, list[float], list[float] | None]]:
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
            rid, logprobs, entropies = _extract(obj, lineno)
            if any(lp > 1e-9 for lp in logprobs):
                raise ValueError(f"line {lineno}: logprob must be <= 0")
            if entropies is not None and any(e < 0 for e in entropies):
                raise ValueError(f"line {lineno}: entropy must be >= 0")
            records.append((rid, logprobs, entropies))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not records:
        raise ValueError("no records found")
    return records


def _summary(logprobs: list[float], entropies: list[float] | None) -> dict:
    nll = -sum(logprobs)
    return {
        "n_tokens": len(logprobs),
        "total_nll": nll,
        "mean_logprob": -nll / len(logprobs),
        "perplexity": math.exp(nll / len(logprobs)),
        "mean_entropy": (sum(entropies) / len(entropies)) if entropies is not None else None,
        "has_entropy": entropies is not None,
    }


def analyze(records: list[tuple[str, list[float], list[float] | None]]) -> dict:
    if not records:
        raise ValueError("no records found")
    per_record = []
    total_tokens = total_nll = 0
    entropy_tokens = 0
    entropy_sum = 0.0
    for rid, logprobs, entropies in records:
        row = {"id": rid, **_summary(logprobs, entropies)}
        per_record.append(row)
        total_tokens += len(logprobs)
        total_nll += -sum(logprobs)
        if entropies is not None:
            entropy_tokens += len(entropies)
            entropy_sum += sum(entropies)
    return {
        "schema": SCHEMA,
        "n_records": len(records),
        "total_tokens": total_tokens,
        "total_nll": total_nll,
        "mean_logprob": -total_nll / total_tokens,
        "perplexity": math.exp(total_nll / total_tokens),
        "mean_per_record_perplexity": sum(r["perplexity"] for r in per_record) / len(per_record),
        "mean_entropy": (entropy_sum / entropy_tokens) if entropy_tokens else None,
        "entropy_token_coverage": entropy_tokens / total_tokens,
        "per_record": per_record,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Perplexity + entropy summary over JSONL token logprobs")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true", help="emit JSON instead of text summary")
    p.add_argument("--max-perplexity", type=float, default=None, help="exit 2 if overall perplexity exceeds this")
    p.add_argument("--max-entropy", type=float, default=None, help="exit 2 if mean entropy exceeds this")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input))
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"records={result['n_records']} tokens={result['total_tokens']} "
              f"perplexity={result['perplexity']:.4f} "
              f"mean_per_record_perplexity={result['mean_per_record_perplexity']:.4f} "
              f"mean_entropy={result['mean_entropy']}")
    if args.max_perplexity is not None and result["perplexity"] > args.max_perplexity:
        return 2
    if args.max_entropy is not None and result["mean_entropy"] is not None and result["mean_entropy"] > args.max_entropy:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
