#!/usr/bin/env python3
"""Pairwise win-rate calculator: head-to-head + per-model rates with Wilson CIs.

Zero-dependency, offline, deterministic CLI over pairwise comparison JSONL.
For every model and every head-to-head pair it reports the raw win rate, the
tie-adjusted (ties split, Bradley-Terry score) percentage, the decisive
(ties dropped) percentage, and Wilson score confidence intervals for the two
tie-handling conventions.

Collision map (why this exists next to the neighbours):
  - scripts/pairwise_elo.py  -> global Bradley-Terry STRENGTHS + Elo ladder.
  - tools/wilson_bootstrap_ci.py -> Wilson/bootstrap for ONE pass/fail vector.
  - tools/bootstrap_ci.py    -> seeded PAIRED bootstrap delta of score vectors.
  Nothing computes per-model AND per-pair head-to-head win-rate percentages
  with tie-adjusted + decisive views and their Wilson CIs from comparison
  records. That is this tool.

Input (JSONL, one comparison per line; aliases mirror pairwise_elo.py):
  {"a": "model-x", "b": "model-y", "winner": "a"|"b"|"tie"|"draw"|<model id>}
  a/model_a and b/model_b accepted; {"winner": w, "loser": l} accepted.

Laws (pinned by tools/test_pairwise_winrate.py):
  L1  Wilson score interval (Brown/Cao/DasGupta 2001), clamped to [0, 1]:
        center = (p + z^2/2n) / (1 + z^2/n)
        half   = z/(1 + z^2/n) * sqrt(p(1-p)/n + z^2/4n^2)
      7/10 at 95% -> [0.396778, 0.892209] (exact z; Wikipedia rounds z to 1.96).
  L2  tie-adjusted score = (wins + 0.5*ties)/games — the Bradley-Terry MLE
      win probability restricted to one pair; its Wilson CI uses n=games and
      fractional successes wins + 0.5*ties (documented approximation).
  L3  decisive rate = wins/(wins+losses); None when no decisive game exists
      (never silently reported as 0 or 1).
  L4  pair identity is the alphabetically sorted model tuple; pair rates are
      always the FIRST model's rate, so the same matchups produce byte-identical
      rows regardless of record field order.
  L5  z comes from bisection on math.erf (no scipy); z is strictly increasing
      in confidence; confidence must lie in (0.5, 1) exclusive else rc 3.
  L6  models/pairs sorted by (-tie_adjusted_rate or first-model rate, name);
      --min-games filters rows from the report (totals keep counting).
  L7  gate --gate MODEL=RATE checks the tie-adjusted rate >= RATE; any miss
      prints "GATE FAIL ..." on stderr and exits 1. Unknown gate model -> rc 3.
  L8  rc law (house): 0 clean / 1 gate fail / 2 argparse usage / 3 input law
      or IO error. Input errors never traceback.
  L9  --generate N --seed S --tie-rate R emits N synthetic JSONL rows from
      random.Random(S) only (no clock, no hash order): same seed -> same bytes;
      emitted rows re-parse through the same loader (round-trip law).
  L10 every run is byte-deterministic: two invocations on the same input diff
      clean across table, --json and --markdown.

Schema id: l3-portfolio/pairwise-winrate/v1

REFERENCES:
  Wilson, E. B. (1927) "Probable Inference, the Law of Succession..." JASA 22.
  Brown, Cai, DasGupta (2001) "Interval Estimation for a Binomial Proportion",
    Statist. Sci. 16(2) — https://projecteuclid.org/journals/statistical-science
  Bradley, Ralph & Terry, Milton (1952) Rank analysis of incomplete block
    designs, Biometrika 39.
  Chatbot Arena-style pairwise evaluation, ties counted half —
    https://lmsys.org/blog/2023-05-03-arena/
  Reporting law for LLM-judge evals — win rate, tie rate, n and an interval
    together, never a bare percentage:
    https://kushalranaai.github.io/Learn_llm/learn/evaluation/llm-as-judge/pairwise-vs-pointwise/
  Davidson (1970) paired-comparison extension modelling draws explicitly
    (counting ties half here is the documented simplification):
    https://ww2.amstat.org/meetings/jsm/2026/onlineprogram/abstract.cfm?sid=5805&tid=5806
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict

SCHEMA = "l3-portfolio/pairwise-winrate/v1"


class InputLaw(Exception):
    """Raised for any record/input violation; main() maps it to rc 3."""


# ---------------------------------------------------------------- statistics

def z_from_confidence(conf: float) -> float:
    """Two-sided normal quantile z with P(|Z|<=z) = conf, by bisection on erf.

    >>> round(z_from_confidence(0.95), 6)
    1.959964
    """
    target = (1.0 + conf) / 2.0
    lo, hi = 0.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        phi = 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0)))
        if phi < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def wilson_ci(successes: float, n: int, z: float):
    """Wilson score interval for successes/n; (None, None) when n == 0.

    >>> lo, hi = wilson_ci(7, 10, z_from_confidence(0.95))
    >>> (round(lo, 6), round(hi, 6))
    (0.396778, 0.892209)
    """
    if n <= 0:
        return None, None
    p = successes / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z / denom * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    return max(0.0, center - half), min(1.0, center + half)


# --------------------------------------------------------------------- input

def _model(v, lineno, field):
    if not isinstance(v, str) or not v.strip():
        raise InputLaw(f"line {lineno}: {field} must be a non-empty string")
    return v.strip()


def _pick(obj, keys, lineno):
    for k in keys:
        if k in obj:
            return obj[k]
    raise InputLaw(f"line {lineno}: missing one of {list(keys)}")


def parse_record(obj, lineno):
    """One dict -> (a, b, outcome) with outcome in {'a','b','tie'}."""
    if not isinstance(obj, dict):
        raise InputLaw(f"line {lineno}: expected JSON object")
    if "winner" in obj and "loser" in obj:
        a = _model(obj["winner"], lineno, "winner")
        b = _model(obj["loser"], lineno, "loser")
        return a, b, "a"
    a = _model(_pick(obj, ("a", "model_a"), lineno), lineno, "a")
    b = _model(_pick(obj, ("b", "model_b"), lineno), lineno, "b")
    raw = _pick(obj, ("winner", "outcome"), lineno)
    if not isinstance(raw, str):
        raise InputLaw(f"line {lineno}: winner must be a string")
    w = raw.strip().lower()
    if w in ("a", "b", "tie", "draw"):
        outcome = "tie" if w in ("tie", "draw") else w
    elif raw == a:
        outcome = "a"
    elif raw == b:
        outcome = "b"
    else:
        raise InputLaw(
            f"line {lineno}: winner {raw!r} is not a/b/tie/{a!r}/{b!r}")
    if a == b:
        raise InputLaw(f"line {lineno}: a and b must differ")
    return a, b, outcome


def load_jsonl(path):
    """Read JSONL from path or '-' (stdin); list of (a, b, outcome)."""
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        rows = []
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InputLaw(f"line {lineno}: invalid JSON: {exc}") from exc
            rows.append(parse_record(obj, lineno))
        return rows
    finally:
        if handle is not sys.stdin:
            handle.close()


# ---------------------------------------------------------------- aggregation

def _rates(wins, ties, losses, z):
    games = wins + ties + losses
    tie_score = wins + 0.5 * ties
    ta_rate = tie_score / games if games else None
    ta_ci = wilson_ci(tie_score, games, z)
    decisive = wins + losses
    d_rate = wins / decisive if decisive else None
    d_ci = wilson_ci(wins, decisive, z)
    return {
        "games": games, "wins": wins, "ties": ties, "losses": losses,
        "win_rate": wins / games if games else None,
        "tie_rate": ties / games if games else None,
        "loss_rate": losses / games if games else None,
        "tie_adjusted_rate": ta_rate,
        "tie_adjusted_pct": None if ta_rate is None else 100.0 * ta_rate,
        "tie_adjusted_wilson": {"low": ta_ci[0], "high": ta_ci[1]},
        "decisive_games": decisive,
        "decisive_rate": d_rate,
        "decisive_pct": None if d_rate is None else 100.0 * d_rate,
        "decisive_wilson": {"low": d_ci[0], "high": d_ci[1]},
    }


def analyze(rows, confidence=0.95, min_games=0):
    """rows: list of (a, b, outcome) -> schema l3-portfolio/pairwise-winrate/v1."""
    if not rows:
        raise InputLaw("no comparisons: empty input")
    if not (0.5 < confidence < 1.0):
        raise InputLaw(f"confidence {confidence} must be in (0.5, 1) exclusive")
    if min_games < 0:
        raise InputLaw("--min-games must be >= 0")
    z = z_from_confidence(confidence)
    tally = defaultdict(lambda: [0, 0, 0])          # model -> [w, t, l]
    ptally = defaultdict(lambda: [0, 0, 0])         # (lo,hi) -> [w_of_lo, t, l]
    for a, b, outcome in rows:
        if outcome == "tie":
            tally[a][1] += 1
            tally[b][1] += 1
            key = tuple(sorted((a, b)))
            ptally[key][1] += 1
        else:
            win, lose = (a, b) if outcome == "a" else (b, a)
            tally[win][0] += 1
            tally[lose][2] += 1
            key = tuple(sorted((a, b)))
            slot = 0 if key[0] == win else 2
            ptally[key][slot] += 1
        for m in (a, b):  # ensure every player appears even with all-ties
            _ = tally[m]
    models = []
    for m, (w, t, ls) in tally.items():
        row = {"model": m}
        row.update(_rates(w, t, ls, z))
        models.append(row)
    models.sort(key=lambda r: (-(r["tie_adjusted_rate"] or 0.0), r["model"]))
    pairs = []
    for (ma, mb), (w, t, ls) in ptally.items():
        row = {"a": ma, "b": mb}
        row.update(_rates(w, t, ls, z))
        pairs.append(row)
    pairs.sort(key=lambda r: (r["a"], r["b"]))
    return {
        "schema": SCHEMA,
        "n_comparisons": len(rows),
        "n_models": len(models),
        "n_pairs": len(pairs),
        "confidence": confidence,
        "z": z,
        "min_games": min_games,
        "models": [r for r in models if r["games"] >= min_games],
        "pairs": [r for r in pairs if r["games"] >= min_games],
        "models_reported": sum(1 for r in models if r["games"] >= min_games),
        "pairs_reported": sum(1 for r in pairs if r["games"] >= min_games),
    }


# -------------------------------------------------------------------- render

def _fmt(v, nd=4):
    return "n/a" if v is None else f"{v:.{nd}f}"


def _pct(v):
    return "n/a" if v is None else f"{100.0 * v:.1f}%"


def _noun(n, word):
    return f"{n} {word}{'s' if n != 1 else ''}"


def render_table(res):
    lines = [
        f"pairwise win rates — {_noun(res['n_comparisons'], 'comparison')}, "
        f"{_noun(res['n_models'], 'model')}, {_noun(res['n_pairs'], 'pair')}, "
        f"{res['confidence'] * 100:.0f}% CI (z={res['z']:.4f})",
        "",
        "MODEL            games   win%  tie%   loss%  tie-adj%  "
        f"Wilson {res['confidence'] * 100:.0f}%          decisive%",
        "-" * 88,
    ]
    for r in res["models"]:
        ci = r["tie_adjusted_wilson"]
        lines.append(
            f"{r['model']:<16} {r['games']:>5}  {_pct(r['win_rate'])!s:>5}  "
            f"{_pct(r['tie_rate']):>5}  {_pct(r['loss_rate']):>5}  "
            f"{_pct(r['tie_adjusted_rate']):>7}   "
            f"[{_fmt(ci['low'])}, {_fmt(ci['high'])}]  "
            f"{_pct(r['decisive_rate']):>6}")
    lines += ["",
              "PAIR (rate is for the first model)".ljust(88),
              "-" * 88]
    for r in res["pairs"]:
        ci = r["tie_adjusted_wilson"]
        lines.append(
            f"{r['a']} vs {r['b']}".ljust(40)[:40]
            + f" {r['games']:>5}  "
            + f"{_pct(r['win_rate']):>5}  {_pct(r['tie_rate']):>5}  "
            + f"{_pct(r['loss_rate']):>5}  {_pct(r['tie_adjusted_rate']):>7}   "
            + f"[{_fmt(ci['low'])}, {_fmt(ci['high'])}]  "
            + f"{_pct(r['decisive_rate']):>6}")
    return "\n".join(lines)


def render_markdown(res):
    out = [
        f"## Pairwise win rates ({res['confidence'] * 100:.0f}% Wilson CIs)",
        "",
        f"{res['n_comparisons']} comparisons, {res['n_models']} models, "
        f"{res['n_pairs']} pairs.",
        "",
        "| Model | Games | Win % | Tie % | Loss % | Tie-adjusted % | "
        "Wilson 95% | Decisive % |",
        "|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for r in res["models"]:
        ci = r["tie_adjusted_wilson"]
        out.append(
            f"| {r['model']} | {r['games']} | {_pct(r['win_rate'])} | "
            f"{_pct(r['tie_rate'])} | {_pct(r['loss_rate'])} | "
            f"{_pct(r['tie_adjusted_rate'])} | "
            f"[{_fmt(ci['low'])}, {_fmt(ci['high'])}] | "
            f"{_pct(r['decisive_rate'])} |")
    out += ["", "| Pair | Games | Tie-adjusted % (first model) | Wilson 95% |",
            "|---|---:|---:|---|"]
    for r in res["pairs"]:
        ci = r["tie_adjusted_wilson"]
        out.append(f"| {r['a']} vs {r['b']} | {r['games']} | "
                   f"{_pct(r['tie_adjusted_rate'])} | "
                   f"[{_fmt(ci['low'])}, {_fmt(ci['high'])}] |")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ generator

_STRENGTHS = {"strong-model": 4.0, "mid-model": 1.0, "weak-model": 0.25}


def generate_rows(num, seed, tie_rate=0.10):
    """Seeded synthetic comparisons: BT model, ties emitted at tie_rate."""
    if num < 1:
        raise InputLaw("--generate needs >=1")
    if not (0.0 <= tie_rate < 1.0):
        raise InputLaw("--tie-rate must be in [0, 1)")
    rng = random.Random(seed)
    names = list(_STRENGTHS)
    rows = []
    for _ in range(num):
        a, b = rng.sample(names, 2)
        p_a = _STRENGTHS[a] / (_STRENGTHS[a] + _STRENGTHS[b])
        if rng.random() < tie_rate:
            w = "tie"
        else:
            w = "a" if rng.random() < p_a else "b"
        rows.append({"a": a, "b": b, "winner": w})
    return rows


def render_jsonl(rows):
    return "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n"


# ----------------------------------------------------------------------- CLI

def _parse_gate(spec):
    if "=" not in spec:
        raise InputLaw(f"--gate needs MODEL=RATE, got {spec!r}")
    model, _, raw = spec.partition("=")
    try:
        rate = float(raw)
    except ValueError:
        raise InputLaw(f"--gate rate {raw!r} is not a number") from None
    if not (0.0 <= rate <= 1.0):
        raise InputLaw(f"--gate rate {rate} must be in [0, 1]")
    return model, rate


def check_gates(res, gates):
    """gates: list of (model, rate) -> list of failure strings."""
    by_model = {r["model"]: r for r in res["models"]}
    fails = []
    for model, rate in gates:
        row = by_model.get(model)
        if row is None:
            raise InputLaw(f"gate model {model!r} not present in input")
        obs = row["tie_adjusted_rate"]
        if obs < rate:
            fails.append(
                f"{model}: GATE FAIL tie-adjusted {_fmt(obs)} < {rate:.4f}")
    return fails


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="Pairwise win rates (tie-adjusted + decisive) with "
                    "Wilson CIs over comparison JSONL")
    p.add_argument("input", nargs="?", default="-",
                   help="JSONL path, '-' or omitted for stdin")
    p.add_argument("--confidence", type=float, default=0.95)
    p.add_argument("--min-games", type=int, default=0,
                   help="drop models/pairs with fewer games from the report")
    p.add_argument("--gate", action="append", default=[], metavar="MODEL=RATE",
                   help="require tie-adjusted rate >= RATE (repeatable)")
    p.add_argument("--json", action="store_true", help="machine-readable JSON")
    p.add_argument("--json-out", metavar="PATH", help="also write JSON here")
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--quiet", action="store_true",
                   help="one-line WINRATE CLEAN|GATE rc=... summary")
    p.add_argument("--generate", type=int, metavar="N",
                   help="emit N synthetic JSONL rows to stdout and exit")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--tie-rate", type=float, default=0.10)
    args = p.parse_args(argv)

    try:
        if args.generate is not None:
            sys.stdout.write(render_jsonl(
                generate_rows(args.generate, args.seed, args.tie_rate)))
            return 0
        rows = load_jsonl(args.input)
        res = analyze(rows, args.confidence, args.min_games)
        gates = [_parse_gate(g) for g in args.gate]
        fails = check_gates(res, gates)
    except InputLaw as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3

    payload = json.dumps(res, sort_keys=True, indent=1)
    if args.json_out:
        try:
            with open(args.json_out, "w", encoding="utf-8") as fh:
                fh.write(payload + "\n")
        except OSError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 3
    for msg in fails:
        print(msg, file=sys.stderr)
    if args.quiet:
        state = "GATE" if fails else "CLEAN"
        print(f"WINRATE {state} rc={1 if fails else 0} "
              f"comparisons={res['n_comparisons']} models={res['n_models']} "
              f"pairs={res['n_pairs']}")
    elif args.json:
        sys.stdout.write(payload + "\n")
    elif args.markdown:
        sys.stdout.write(render_markdown(res))
    else:
        print(render_table(res))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
