#!/usr/bin/env python3
"""Pairwise LLM-judge position-swap & length-bias auditor.

Each pair_id must appear twice, once with candidate ``a`` presented first and
once with ``b`` first. Input JSONL: {pair_id, first: "a"|"b",
winner: "a"|"b"|"tie", len_a, len_b} (aliases pair_id/id, first/presented_first/
order, winner/choice/pick, len_a/a_len/length_a, len_b/b_len/length_b).
Reports: first-win rate (position bias), swap consistency (same candidate
wins both presentations), position-driven pairs (first wins both times),
length-win rate over decisive unequal-length verdicts, and mean
(len_winner - len_loser). --max-position-bias exits 2 iff |first_win_rate-0.5|
exceeds it; --max-longer-win-rate exits 2 iff longer-win rate exceeds it.
--generate unbiased|position|length|both emits deterministic swapped pairs.
Schema continuous/pair-bias/v1. Stdlib only, offline.
"""
from __future__ import annotations

import argparse, json, random, sys
from collections import defaultdict

SCHEMA = "continuous/pair-bias/v1"
_ID_KEYS = ("pair_id", "id", "pair", "item_id")
_FIRST_KEYS = ("first", "presented_first", "order", "first_presented")
_WIN_KEYS = ("winner", "choice", "judge_pick", "pick")
_LA_KEYS = ("len_a", "a_len", "length_a", "a_length")
_LB_KEYS = ("len_b", "b_len", "length_b", "b_length")
_MODES = ("unbiased", "position", "length", "both")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj and obj[k] not in (None, ""):
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _side(value, lineno, field):
    if isinstance(value, str) and value.strip().lower() in ("a", "b"):
        return value.strip().lower()
    raise ValueError(f"line {lineno}: {field} must be 'a' or 'b', got {value!r}")


def _winner(value, lineno):
    if isinstance(value, str) and value.strip().lower() in ("a", "b", "tie"):
        return value.strip().lower()
    raise ValueError(f"line {lineno}: winner must be a/b/tie, got {value!r}")


def _length(value, lineno, field):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"line {lineno}: {field} must be a non-negative int, got {value!r}")
    return value


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    rows = []
    try:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected object")
            pid = _pick(obj, _ID_KEYS, lineno)
            if not isinstance(pid, str) or not pid.strip():
                raise ValueError(f"line {lineno}: pair_id must be a non-empty string")
            rows.append({"pair_id": pid, "first": _side(_pick(obj, _FIRST_KEYS, lineno), lineno, "first"),
                         "winner": _winner(_pick(obj, _WIN_KEYS, lineno), lineno),
                         "len_a": _length(_pick(obj, _LA_KEYS, lineno), lineno, "len_a"),
                         "len_b": _length(_pick(obj, _LB_KEYS, lineno), lineno, "len_b")})
        if not rows:
            raise ValueError("no records")
        return rows
    finally:
        if path != "-":
            handle.close()


def generate(n_pairs, seed, mode):
    if n_pairs < 1:
        raise ValueError("n_pairs must be >= 1")
    if mode not in _MODES:
        raise ValueError(f"unknown mode {mode!r}")
    rng = random.Random(seed)
    rows = []
    for i in range(n_pairs):
        len_a, len_b = rng.randint(50, 500), rng.randint(50, 500)
        # Latent quality: a is better with prob 0.5; biases perturb the pick.
        better = "a" if rng.random() < 0.5 else "b"
        for first in ("a", "b"):
            r = rng.random()
            if mode == "unbiased":
                winner = better
            elif mode == "position":
                winner = first if r < 0.75 else ("b" if first == "a" else "a")
            elif mode == "length":
                longer = "a" if len_a > len_b else "b" if len_b > len_a else better
                winner = longer if r < 0.8 else better
            else:  # both
                winner = first if r < 0.6 else better
            rows.append({"pair_id": f"pair-{i}", "first": first, "winner": winner,
                         "len_a": len_a, "len_b": len_b})
    return rows


def analyze(rows):
    if not rows:
        raise ValueError("no records")
    by_pair = defaultdict(list)
    for r in rows:
        by_pair[r["pair_id"]].append(r)
    complete, incomplete = [], 0
    for pid, group in by_pair.items():
        if len(group) == 2 and {g["first"] for g in group} == {"a", "b"}:
            complete.append(group)
        else:
            incomplete += 1
    if not complete:
        raise ValueError("no complete swapped pairs (need both first=a and first=b per pair_id)")
    decisive = [r for g in complete for r in g if r["winner"] != "tie"]
    first_wins = sum(1 for r in decisive if r["winner"] == r["first"])
    first_rate = first_wins / len(decisive) if decisive else 0.0
    consistent = position_driven = 0
    for g in complete:
        winners = {r["winner"] for r in g}
        if len(winners) == 1 and winners != {"tie"}:
            consistent += 1
        if all(r["winner"] == r["first"] for r in g):
            position_driven += 1
    unequal = [r for r in decisive if r["len_a"] != r["len_b"]]
    longer_wins = sum(1 for r in unequal if (r["winner"] == "a") == (r["len_a"] > r["len_b"]))
    diffs = [(r["len_a"] - r["len_b"]) * (1 if r["winner"] == "a" else -1) for r in decisive]
    return {
        "schema": SCHEMA, "n_rows": len(rows), "n_pairs": len(by_pair),
        "n_complete_pairs": len(complete), "n_incomplete_pairs": incomplete,
        "n_decisive": len(decisive), "first_win_rate": first_rate,
        "position_bias": abs(first_rate - 0.5),
        "consistency_rate": consistent / len(complete),
        "position_driven_rate": position_driven / len(complete),
        "longer_win_rate": (longer_wins / len(unequal)) if unequal else None,
        "mean_winner_minus_loser_len": (sum(diffs) / len(diffs)) if diffs else 0.0,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description="Pairwise judge position-swap & length-bias auditor")
    p.add_argument("--input", default=None, help="JSONL swapped verdicts (or - for stdin); omit with --generate")
    p.add_argument("--generate", type=int, default=None, help="generate N swapped pairs")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--mode", default="unbiased", choices=list(_MODES))
    p.add_argument("--emit-jsonl", action="store_true", help="with --generate, print rows instead of analysis")
    p.add_argument("--max-position-bias", type=float, default=None, help="exit 2 iff |first_win_rate-0.5| above this")
    p.add_argument("--max-longer-win-rate", type=float, default=None, help="exit 2 iff longer-win rate above this")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        if args.generate is not None:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit_jsonl:
                for r in rows:
                    print(json.dumps(r))
                return 0
        elif args.input:
            rows = load_jsonl(args.input)
        else:
            p.error("--input or --generate required")
        result = analyze(rows)
    except (OSError, ValueError) as exc:
        print(f"pair-bias: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"n_pairs={result['n_complete_pairs']} first_win_rate={result['first_win_rate']:.4f} "
              f"position_bias={result['position_bias']:.4f} consistency={result['consistency_rate']:.4f} "
              f"longer_win_rate={result['longer_win_rate']}")
    if args.max_position_bias is not None and result["position_bias"] > args.max_position_bias:
        return 2
    if args.max_longer_win_rate is not None and result["longer_win_rate"] is not None and result["longer_win_rate"] > args.max_longer_win_rate:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
