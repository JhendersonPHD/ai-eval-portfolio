#!/usr/bin/env python3
"""Pairwise judge length-bias diagnostic over preference JSONL.

Input: one record per judged pair, ``{"a_len": <int>, "b_len": <int>,
"winner": "a"|"b"|"tie"}`` (aliases: len_a/length_a/a_length for a_len,
len_b/length_b/b_length for b_len; winner/choice/judge_pick/pick for winner;
0/1/-1 map to a/b/tie). Optional ``quality_a``/``quality_b`` (aliases
score_a/score_b) enable the quality-controlled check: among pairs where the
shorter answer has strictly higher quality, how often the longer one wins.

Metrics: longer/shorter win rates over decisive pairs with unequal lengths,
Pearson correlation between ``len_a - len_b`` and outcome (+1/-1/0), and the
quality-controlled longer-win rate. ``--max-longer-win-rate`` exits 2 iff the
longer-win rate exceeds the ceiling. ``--generate N --seed S --bias P`` builds
deterministic synthetic preferences (winner is the longer answer with
probability P, independent of quality) instead of reading a file; with
``--emit-jsonl`` it prints those rows instead of the analysis.
Schema ``continuous/length-bias/v1``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys

SCHEMA = "continuous/length-bias/v1"
_A_KEYS = ("a_len", "len_a", "length_a", "a_length", "tokens_a")
_B_KEYS = ("b_len", "len_b", "length_b", "b_length", "tokens_b")
_W_KEYS = ("winner", "choice", "judge_pick", "pick")
_QA_KEYS = ("quality_a", "score_a")
_QB_KEYS = ("quality_b", "score_b")


def _length(value: object, lineno: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"line {lineno}: {field} must be a non-negative int, got {value!r}")
    return value


def _winner(value: object, lineno: int) -> str:
    if isinstance(value, bool):
        raise ValueError(f"line {lineno}: winner must be a/b/tie, got {value!r}")
    if value in ("a", "A", 0):
        return "a"
    if value in ("b", "B", 1):
        return "b"
    if value in ("tie", "Tie", "TIE", "-1"):
        return "tie"
    raise ValueError(f"line {lineno}: winner must be a/b/tie, got {value!r}")


def _quality(value: object, lineno: int, field: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"line {lineno}: {field} must be a finite number, got {value!r}")
    return float(value)


def load_jsonl(path: str) -> list[tuple[int, int, str, float | None, float | None]]:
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
            a_len = next((obj[k] for k in _A_KEYS if k in obj), None)
            b_len = next((obj[k] for k in _B_KEYS if k in obj), None)
            winner = next((obj[k] for k in _W_KEYS if k in obj), None)
            if a_len is None or b_len is None or winner is None:
                raise ValueError(f"line {lineno}: missing a_len/b_len/winner")
            qa = next((obj[k] for k in _QA_KEYS if k in obj), None)
            qb = next((obj[k] for k in _QB_KEYS if k in obj), None)
            records.append((_length(a_len, lineno, "a_len"), _length(b_len, lineno, "b_len"),
                            _winner(winner, lineno), _quality(qa, lineno, "quality_a"),
                            _quality(qb, lineno, "quality_b")))
        if not records:
            raise ValueError("no records")
        return records
    finally:
        if path != "-":
            handle.close()


def generate(n: int, seed: int, bias: float) -> list[tuple[int, int, str, float | None, float | None]]:
    if n < 1:
        raise ValueError("n must be >= 1")
    if not 0.0 <= bias <= 1.0:
        raise ValueError("bias must be in [0, 1]")
    rng = random.Random(seed)
    records = []
    for _ in range(n):
        a_len = rng.randint(20, 2000)
        b_len = rng.randint(20, 2000)
        if a_len == b_len:
            b_len += 1
        qa, qb = rng.uniform(0, 10), rng.uniform(0, 10)
        longer = "a" if a_len > b_len else "b"
        winner = longer if rng.random() < bias else ("b" if longer == "a" else "a")
        records.append((a_len, b_len, winner, qa, qb))
    return records


def _pearson(xs: list[float], ys: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    cov = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    denom = math.sqrt(sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys))
    return cov / denom if denom else 0.0


def analyze(records: list[tuple[int, int, str, float | None, float | None]]) -> dict:
    if not records:
        raise ValueError("no records")
    unequal = [(a, b, w) for a, b, w, _, _ in records if a != b]
    decisive = [(a, b, w) for a, b, w in unequal if w != "tie"]
    longer_wins = sum(1 for a, b, w in decisive if (a > b) == (w == "a"))
    denom = len(decisive)
    qc_n = qc_longer_wins = 0
    for a, b, w, qa, qb in records:
        if qa is None or qb is None or qa == qb or a == b or w == "tie":
            continue
        shorter_higher = (a < b and qa > qb) or (b < a and qb > qa)
        if shorter_higher:
            qc_n += 1
            qc_longer_wins += 1 if (a > b) == (w == "a") else 0
    outcome = [1.0 if w == "a" else -1.0 if w == "b" else 0.0 for _, _, w, _, _ in records]
    return {"schema": SCHEMA, "n": len(records), "n_decisive": denom,
            "n_length_tied": len(records) - len(unequal), "n_ties": sum(1 for r in records if r[2] == "tie"),
            "longer_win_rate": longer_wins / denom if denom else 0.0,
            "shorter_win_rate": (denom - longer_wins) / denom if denom else 0.0,
            "length_diff_outcome_corr": _pearson([float(a - b) for a, b, _, _, _ in records], outcome),
            "quality_controlled": {"n": qc_n,
                                   "longer_wins_despite_lower_quality_rate": qc_longer_wins / qc_n if qc_n else 0.0}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Pairwise judge length-bias diagnostic over preference JSONL")
    p.add_argument("--input", default=None, help="JSONL {a_len, b_len, winner} (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N synthetic preference rows")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--bias", type=float, default=0.5, help="P(longer wins) in synthetic mode")
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--max-longer-win-rate", type=float, default=None, help="exit 2 iff longer-win rate above this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            records = generate(args.generate, args.seed, args.bias)
            if args.emit_jsonl:
                for a, b, w, qa, qb in records:
                    print(json.dumps({"a_len": a, "b_len": b, "winner": w, "quality_a": qa, "quality_b": qb}))
                return 0
        elif args.input:
            records = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
    except (OSError, ValueError) as exc:
        print(f"length-bias: {exc}", file=sys.stderr)
        return 1
    result = analyze(records)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n={result['n']} decisive={result['n_decisive']} longer_win_rate={result['longer_win_rate']:.4f} "
              f"shorter_win_rate={result['shorter_win_rate']:.4f} length_diff_outcome_corr={result['length_diff_outcome_corr']:.4f} "
              f"quality_controlled_n={result['quality_controlled']['n']} "
              f"longer_wins_despite_lower_quality_rate={result['quality_controlled']['longer_wins_despite_lower_quality_rate']:.4f}")
    if args.max_longer_win_rate is not None and result["longer_win_rate"] > args.max_longer_win_rate:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
