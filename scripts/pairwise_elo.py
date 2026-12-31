#!/usr/bin/env python3
"""Bradley-Terry / Elo leaderboard from pairwise judge JSONL.

Input: {"a": "model-x", "b": "model-y", "winner": "a"|"b"|"tie"|"<model id>"}
(aliases: model_a/model_b; or {"winner": ..., "loser": ...}).
Bradley-Terry strengths are fit globally (Hunter MM iterations, ties as
0.5 wins) so the result is order-independent; Elo = 1200 + 400*log10(theta)
with geometric-mean(theta)=1. A sequential Elo pass (file order, --k,
--initial-rating) is reported alongside for comparison.
Schema: continuous/pairwise-elo/v1.
"""
from __future__ import annotations

import argparse, json, math, random, sys
from collections import defaultdict

SCHEMA = "continuous/pairwise-elo/v1"
_MODES = ("strong", "random", "weak")


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _model(v, lineno, field):
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"line {lineno}: {field} must be a non-empty string")
    return v


def load_jsonl(path):
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        rows = []
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            if "winner" in obj and "loser" in obj:
                a, b = _model(obj["winner"], lineno, "winner"), _model(obj["loser"], lineno, "loser")
                winner = "a"
            else:
                a = _model(_pick(obj, ("a", "model_a"), lineno), lineno, "a")
                b = _model(_pick(obj, ("b", "model_b"), lineno), lineno, "b")
                raw = _pick(obj, ("winner", "outcome"), lineno)
                if not isinstance(raw, str):
                    raise ValueError(f"line {lineno}: winner must be a string")
                w = raw.strip().lower()
                if w in ("a", "b", "tie", "draw"):
                    winner = "tie" if w in ("tie", "draw") else w
                elif raw == a:
                    winner = "a"
                elif raw == b:
                    winner = "b"
                else:
                    raise ValueError(f"line {lineno}: winner {raw!r} is not a/b/tie/{a!r}/{b!r}")
            if a == b:
                raise ValueError(f"line {lineno}: a and b must differ")
            rows.append((a, b, winner))
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


def _bt_fit(rows, max_iter, tol):
    models = sorted({m for r in rows for m in r[:2]})
    wins = defaultdict(float); games = defaultdict(int)
    pair_games = defaultdict(int)
    for a, b, w in rows:
        games[a] += 1; games[b] += 1; pair_games[(a, b)] += 1; pair_games[(b, a)] += 1
        if w == "a": wins[a] += 1.0
        elif w == "b": wins[b] += 1.0
        else: wins[a] += 0.5; wins[b] += 0.5
    theta = {m: 1.0 for m in models}
    for _ in range(max_iter):
        new = {}
        for m in models:
            denom = sum(pair_games[(m, o)] / (theta[m] + theta[o]) for o in models if o != m)
            new[m] = wins[m] / denom if denom > 0 and wins[m] > 0 else 1e-12
        # normalize geometric mean to 1 (identifiability)
        gm = math.exp(sum(math.log(v) for v in new.values()) / len(new))
        new = {m: v / gm for m, v in new.items()}
        if max(abs(math.log(new[m] / theta[m])) for m in models) < tol:
            theta = new; break
        theta = new
    return models, wins, games, theta


def _sequential_elo(rows, k, initial, scale):
    ratings = defaultdict(lambda: initial)
    for a, b, w in rows:
        ea = 1.0 / (1.0 + 10.0 ** ((ratings[b] - ratings[a]) / scale))
        score_a = 1.0 if w == "a" else 0.5 if w == "tie" else 0.0
        ratings[a] += k * (score_a - ea)
        ratings[b] += k * ((1.0 - score_a) - (1.0 - ea))
    return dict(ratings)


def analyze(rows, k=32.0, initial=1200.0, scale=400.0, max_iter=1000, tol=1e-10):
    if not rows:
        raise ValueError("need >=1 row")
    models, wins, games, theta = _bt_fit(rows, max_iter, tol)
    seq = _sequential_elo(rows, k, initial, scale)
    leaderboard = []
    for m in models:
        leaderboard.append({
            "model": m, "games": games[m], "wins": wins[m],
            "win_rate": wins[m] / games[m] if games[m] else 0.0,
            "strength": theta[m], "elo": initial + scale * math.log10(theta[m]),
            "sequential_elo": seq[m]})
    leaderboard.sort(key=lambda r: (-r["elo"], r["model"]))
    return {"schema": SCHEMA, "n": len(rows), "n_models": len(models),
            "k": k, "initial_rating": initial, "scale": scale,
            "leaderboard": leaderboard}


def generate(num, seed, mode):
    if num < 1:
        raise ValueError("--generate needs >=1")
    rng = random.Random(seed)
    strengths = {"strong-model": 4.0, "mid-model": 1.0, "weak-model": 0.25}
    models = list(strengths)
    rows = []
    for _ in range(num):
        a, b = rng.sample(models, 2)
        if mode == "random":
            w = rng.choice(["a", "b", "tie"])
        else:
            p_a = strengths[a] / (strengths[a] + strengths[b])
            if mode == "weak":  # judge mostly picks the weaker model
                p_a = 1.0 - p_a
            w = "tie" if rng.random() < 0.1 else ("a" if rng.random() < p_a else "b")
        rows.append((a, b, w))
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Bradley-Terry / Elo leaderboard over pairwise JSONL")
    p.add_argument("input", nargs="?", help="JSONL path, '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--k", type=float, default=32.0)
    p.add_argument("--initial-rating", type=float, default=1200.0)
    p.add_argument("--scale", type=float, default=400.0)
    p.add_argument("--max-iter", type=int, default=1000)
    p.add_argument("--tol", type=float, default=1e-10)
    p.add_argument("--min-games", type=int, default=None, help="exit 2 if any model has fewer games")
    p.add_argument("--generate", type=int, default=None, metavar="N")
    p.add_argument("--mode", choices=_MODES, default="strong")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--emit", action="store_true", help="with --generate, print generated JSONL")
    args = p.parse_args(argv)
    try:
        if args.generate:
            rows = generate(args.generate, args.seed, args.mode)
            if args.emit:
                for a, b, w in rows:
                    print(json.dumps({"a": a, "b": b, "winner": w}))
                return 0
        else:
            rows = load_jsonl(args.input or "-")
        result = analyze(rows, k=args.k, initial=args.initial_rating,
                         scale=args.scale, max_iter=args.max_iter, tol=args.tol)
    except (ValueError, OSError) as exc:
        print(f"pairwise_elo: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for r in result["leaderboard"]:
            print(f"{r['model']}: elo={r['elo']:.2f} strength={r['strength']:.4f} "
                  f"win_rate={r['win_rate']:.4f} games={r['games']} sequential_elo={r['sequential_elo']:.2f}")
    if args.min_games is not None and any(r["games"] < args.min_games for r in result["leaderboard"]):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
