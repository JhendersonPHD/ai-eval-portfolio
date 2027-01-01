#!/usr/bin/env python3
"""Bradley-Terry ratings and Elo from pairwise judge preferences.

Pure Python, stdlib only. Input JSONL (or a JSON array) of
``{"winner": ..., "loser": ...}`` records (aliases ``win``/``lose``,
``preferred``/``rejected``). Log-strengths are fit by Newton iteration
on the Bradley-Terry likelihood (``P(i beats j) = sigmoid(s_i - s_j)``),
centered to mean 0; Elo = 1500 + 400 * s / ln(10), so an Elo gap of
400 is a 10:1 odds ratio. Bootstrap CIs resample comparisons with
replacement (``--resamples`` default 1000, ``--seed`` 42) and refit;
percentile intervals at ``--level`` (default 95). The comparison graph
must be connected or the fit is unidentified (exit 2).

Schema ``l3-portfolio/win-rate-elo/v1``. ``--out`` writes the JSON
report (stdout default). Exit 0 ok, 2 bad input/params.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/win-rate-elo/v1"
ELO_SCALE = 400.0 / math.log(10.0)


def parse_pairs(data):
    """Normalize JSON/JSONL text to [(winner, loser)] or raise ValueError."""
    text = data.strip()
    if not text:
        raise ValueError("empty input")
    if text.startswith("["):
        raw = json.loads(text)
        if not isinstance(raw, list):
            raise ValueError("JSON input must be an array")
    else:
        raw = [json.loads(line) for line in text.splitlines() if line.strip()]
    pairs = []
    for rec in raw:
        if not isinstance(rec, dict):
            raise ValueError("each record must be an object")
        winner = next((rec[k] for k in ("winner", "win", "preferred") if k in rec), None)
        loser = next((rec[k] for k in ("loser", "lose", "rejected") if k in rec), None)
        if not isinstance(winner, str) or not isinstance(loser, str) or not winner or not loser:
            raise ValueError("winner and loser must be non-empty strings")
        if winner == loser:
            raise ValueError("winner and loser must differ")
        pairs.append((winner, loser))
    if not pairs:
        raise ValueError("no comparisons")
    return pairs


def _solve(matrix, vector):
    """Gaussian elimination with partial pivoting; None if singular."""
    n = len(vector)
    aug = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot][col]) < 1e-12:
            return None
        aug[col], aug[pivot] = aug[pivot], aug[col]
        for r in range(col + 1, n):
            factor = aug[r][col] / aug[col][col]
            for c in range(col, n + 1):
                aug[r][c] -= factor * aug[col][c]
    out = [0.0] * n
    for r in range(n - 1, -1, -1):
        out[r] = (aug[r][n] - sum(aug[r][c] * out[c] for c in range(r + 1, n))) / aug[r][r]
    return out


def fit_log_strengths(pairs, max_iter=100, tol=1e-10):
    """Newton fit of centered log-strengths; None if graph disconnected."""
    items = sorted({name for pair in pairs for name in pair})
    index = {name: i for i, name in enumerate(items)}
    wins = [0] * len(items)
    meetings = [[0] * len(items) for _ in items]
    for winner, loser in pairs:
        wins[index[winner]] += 1
        meetings[index[winner]][index[loser]] += 1
        meetings[index[loser]][index[winner]] += 1
    # Connectivity check (BFS from item 0).
    seen, stack = {0}, [0]
    while stack:
        for j, count in enumerate(meetings[stack.pop()]):
            if count and j not in seen:
                seen.add(j)
                stack.append(j)
    if len(seen) < len(items):
        return None
    s = [0.0] * len(items)
    for _ in range(max_iter):
        grad = wins[:]
        hess = [[0.0] * len(items) for _ in items]
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                if not meetings[i][j]:
                    continue
                p = 1.0 / (1.0 + math.exp(-(s[i] - s[j])))
                w = meetings[i][j] * p * (1.0 - p)
                grad[i] -= meetings[i][j] * p
                grad[j] -= meetings[i][j] * (1.0 - p)
                hess[i][i] += w
                hess[j][j] += w
                hess[i][j] -= w
                hess[j][i] -= w
        # Drop last coordinate (identifiability), solve, then center.
        delta = _solve([row[:-1] for row in hess[:-1]], grad[:-1])
        if delta is None:
            return None
        delta.append(0.0)
        s = [value + step for value, step in zip(s, delta)]
        mean = sum(s) / len(s)
        s = [value - mean for value in s]
        if max(abs(step) for step in delta) < tol:
            break
    return {name: s[index[name]] for name in items}


def _percentile(sorted_values, q):
    if not sorted_values:
        return None
    pos = q * (len(sorted_values) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_values[lo] if lo == hi else sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def build_report(pairs, resamples=1000, seed=42, level=95):
    if resamples < 1 or not 0 < level < 100:
        raise ValueError("need --resamples >= 1 and 0 < --level < 100")
    strengths = fit_log_strengths(pairs)
    if strengths is None:
        raise ValueError("comparison graph is disconnected")
    rng = random.Random(seed)
    boot = {name: [] for name in strengths}
    used = 0
    for _ in range(resamples):
        sample = [pairs[rng.randrange(len(pairs))] for _ in range(len(pairs))]
        fit = fit_log_strengths(sample)
        if fit is None:
            continue
        used += 1
        for name in strengths:
            boot[name].append(1500.0 + ELO_SCALE * fit[name])
    alpha = (100 - level) / 2 / 100
    ratings = []
    for name, strength in strengths.items():
        values = sorted(boot[name])
        ratings.append({
            "item": name, "elo": 1500.0 + ELO_SCALE * strength,
            "log_strength": strength,
            "wins": sum(1 for w, _ in pairs if w == name),
            "losses": sum(1 for _, l in pairs if l == name),
            "ci_low": _percentile(values, alpha),
            "ci_high": _percentile(values, 1 - alpha),
        })
    ratings.sort(key=lambda r: (-r["elo"], r["item"]))
    return {"schema": SCHEMA, "n_comparisons": len(pairs), "n_items": len(ratings),
            "resamples": resamples, "resamples_used": used, "seed": seed,
            "level": level, "ratings": ratings}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL/JSON file of {winner, loser} records")
    ap.add_argument("--resamples", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--level", type=float, default=95.0)
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        pairs = parse_pairs(Path(args.input).read_text(encoding="utf-8"))
        report = build_report(pairs, resamples=args.resamples, seed=args.seed, level=args.level)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"win_rate_elo_cli: {exc}", file=sys.stderr)
        return 2
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
