#!/usr/bin/env python3
"""Pairwise A/B judge win-rate and Elo estimator over JSONL comparisons.

Input: one JSON object per line, e.g.

  {"id": "c1", "a": "model-x", "b": "model-y", "winner": "a"}
  {"id": "c2", "model_a": "model-x", "model_b": "model-y", "winner": "model-y"}
  {"id": "c3", "a": "model-x", "b": "model-y", "winner": "tie"}

``winner`` is ``"a"``/``"b"``/``"tie"`` (case-insensitive) or a model id.
Win rate excludes ties (wins / decisive games); win share includes them
(wins / all games). Elo starts at ``--initial-rating`` (default 1200),
updates in file order with ``--k`` (default 32) and scale 400:
``E = 1 / (1 + 10 ** ((Rb - Ra) / 400))``. Schema: ``continuous/winrate-elo/v1``.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict

SCHEMA = "continuous/winrate-elo/v1"


def _pick(obj: dict, keys: tuple[str, ...], lineno: int) -> object:
    for key in keys:
        if key in obj:
            return obj[key]
    raise ValueError(f"line {lineno}: missing one of {keys}")


def _model(value: object, lineno: int, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"line {lineno}: {field} must be a non-empty string")
    return value


def load_jsonl(path: str) -> list[tuple[str, str, str, str]]:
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
            if not isinstance(obj, dict):
                raise ValueError(f"line {lineno}: expected JSON object")
            a = _model(_pick(obj, ("a", "model_a"), lineno), lineno, "a")
            b = _model(_pick(obj, ("b", "model_b"), lineno), lineno, "b")
            if a == b:
                raise ValueError(f"line {lineno}: a and b must differ")
            winner = _pick(obj, ("winner", "winner_model", "winner_id"), lineno)
            if not isinstance(winner, str):
                raise ValueError(f"line {lineno}: winner must be a string")
            low = winner.lower()
            if low == "a":
                outcome = a
            elif low == "b":
                outcome = b
            elif low == "tie":
                outcome = "tie"
            elif winner in (a, b):
                outcome = winner
            else:
                raise ValueError(f"line {lineno}: winner must be 'a', 'b', 'tie', or a model id")
            records.append((str(obj.get("id", f"record-{lineno}")), a, b, outcome))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if not records:
        raise ValueError("no records found")
    return records


def analyze(records: list[tuple[str, str, str, str]], k: float = 32.0,
            initial: float = 1200.0, scale: float = 400.0) -> dict:
    if not records:
        raise ValueError("no records found")
    if k <= 0 or scale <= 0:
        raise ValueError("k and scale must be > 0")
    models: dict[str, dict] = defaultdict(lambda: {"wins": 0, "losses": 0, "ties": 0, "games": 0})
    pairs: dict[tuple[str, str], dict] = {}
    ratings: dict[str, float] = defaultdict(lambda: float(initial))
    for _rid, a, b, outcome in records:
        for m in (a, b):
            models[m]["games"] += 1
            ratings[m]  # ensure initial rating exists
        if outcome == "tie":
            models[a]["ties"] += 1
            models[b]["ties"] += 1
            sa = sb = 0.5
        elif outcome == a:
            models[a]["wins"] += 1
            models[b]["losses"] += 1
            sa, sb = 1.0, 0.0
        else:
            models[b]["wins"] += 1
            models[a]["losses"] += 1
            sa, sb = 0.0, 1.0
        key = tuple(sorted((a, b)))
        row = pairs.setdefault(key, {"models": list(key), "wins": {key[0]: 0, key[1]: 0}, "ties": 0, "games": 0})
        row["games"] += 1
        if outcome == "tie":
            row["ties"] += 1
        else:
            row["wins"][outcome] += 1
        ea = 1.0 / (1.0 + 10.0 ** ((ratings[b] - ratings[a]) / scale))
        ratings[a] += k * (sa - ea)
        ratings[b] += k * (sb - (1.0 - ea))
    model_rows = []
    for name, m in sorted(models.items()):
        decisive = m["wins"] + m["losses"]
        model_rows.append({**m, "model": name, "win_rate": (m["wins"] / decisive) if decisive else None,
                           "win_share": m["wins"] / m["games"], "elo": ratings[name]})
    pair_rows = []
    for row in sorted(pairs.values(), key=lambda r: r["models"]):
        x, y = row["models"]
        decisive = row["wins"][x] + row["wins"][y]
        pair_rows.append({**row, "win_rate_x": (row["wins"][x] / decisive) if decisive else None,
                          "win_share_x": row["wins"][x] / row["games"]})
    return {"schema": SCHEMA, "n_comparisons": len(records), "k": k, "initial_rating": initial,
            "scale": scale, "models": model_rows, "pairs": pair_rows,
            "ratings": {name: ratings[name] for name in sorted(ratings)}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Win-rate + Elo over JSONL pairwise comparisons")
    p.add_argument("--input", required=True, help="JSONL path, or '-' for stdin")
    p.add_argument("--json", action="store_true")
    p.add_argument("--k", type=float, default=32.0)
    p.add_argument("--initial-rating", type=float, default=1200.0)
    p.add_argument("--min-win-rate", type=float, default=None,
                   help="exit 2 if the leading model's win_rate is below this")
    p.add_argument("--min-games", type=int, default=None, help="exit 2 if any model has fewer games")
    args = p.parse_args(argv)
    try:
        result = analyze(load_jsonl(args.input), k=args.k, initial=args.initial_rating)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for m in result["models"]:
            print(f"{m['model']}: elo={m['elo']:.1f} win_rate={m['win_rate']} "
                  f"win_share={m['win_share']:.4f} games={m['games']}")
    if args.min_games is not None and any(m["games"] < args.min_games for m in result["models"]):
        return 2
    if args.min_win_rate is not None:
        rates = [m["win_rate"] for m in result["models"] if m["win_rate"] is not None]
        if not rates or max(rates) < args.min_win_rate:
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
