#!/usr/bin/env python3
"""Brier Skill Score vs climatology baseline, with bootstrap CI.

Input: JSONL / JSON array / {"rows": [...]} of {"p"|"prob"|"probability": 0..1,
"outcome"|"label"|"y": 0/1}. Climatology forecasts the sample base rate
(mean outcome) for every case. BSS = 1 - BS_forecast / BS_climatology
(1 = perfect, 0 = climatology, <0 = worse than climatology).
Bootstrap resamples (p, outcome) pairs with replacement; the climatology
base rate is recomputed inside each resample. Percentile CI.
Stdlib only. Exit 0 ok, 2 bad input / undefined (climatology BS == 0).
"""
import argparse, json, random, sys
from pathlib import Path

SCHEMA = "l3-portfolio/brier-skill/v1"
P_KEYS = ("p", "prob", "probability", "forecast", "pred")
Y_KEYS = ("outcome", "label", "y", "truth", "event")


class InputError(ValueError):
    pass


def _pick(row, keys, where):
    for k in keys:
        if k in row and row[k] is not None:
            return row[k]
    raise InputError(f"{where}: missing one of {'/'.join(keys)}")


def _prob(v, where):
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise InputError(f"{where}: probability not numeric: {v!r}")
    if not 0.0 <= f <= 1.0:
        raise InputError(f"{where}: probability out of [0,1]: {v!r}")
    return f


def _outcome(v, where):
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)) and v in (0, 1):
        return float(v)
    if isinstance(v, str) and v.strip().lower() in ("1", "true", "yes", "pass"):
        return 1.0
    if isinstance(v, str) and v.strip().lower() in ("0", "false", "no", "fail"):
        return 0.0
    raise InputError(f"{where}: outcome not binary: {v!r}")


def ingest(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        rows = []
        for ln, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise InputError(f"line {ln}: bad JSON: {e}")
    else:
        rows = data.get("rows", data.get("data", data)) if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows:
        raise InputError("no records found")
    out = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise InputError(f"record {i}: not an object")
        out.append((_prob(_pick(r, P_KEYS, f"record {i}"), f"record {i}"),
                    _outcome(_pick(r, Y_KEYS, f"record {i}"), f"record {i}")))
    return out


def brier(pairs):
    return sum((p - y) ** 2 for p, y in pairs) / len(pairs)


def skill(pairs):
    """(brier, climatology_brier, bss) or None if climatology BS == 0."""
    base = sum(y for _, y in pairs) / len(pairs)
    clim = brier([(base, y) for _, y in pairs])
    if clim == 0.0:
        return None
    bs = brier(pairs)
    return bs, clim, 1.0 - bs / clim


def compute(pairs, bootstrap=2000, seed=42, confidence=0.95):
    if len(pairs) < 2:
        raise InputError("need at least 2 records")
    if bootstrap < 1:
        raise InputError("--bootstrap must be >= 1")
    if not 0.0 < confidence < 1.0:
        raise InputError("--confidence must be in (0,1)")
    s = skill(pairs)
    if s is None:
        raise InputError("BSS undefined: climatology Brier is 0 (all outcomes identical)")
    bs, clim, bss = s
    rng = random.Random(seed)
    vals = []
    for _ in range(bootstrap):
        sample = [pairs[rng.randrange(len(pairs))] for _ in range(len(pairs))]
        r = skill(sample)
        if r is not None:
            vals.append(r[2])
    vals.sort()
    alpha = (1.0 - confidence) / 2.0
    lo = vals[max(0, int(alpha * len(vals)))] if vals else None
    hi = vals[min(len(vals) - 1, int((1 - alpha) * len(vals)))] if vals else None
    return {"schema": SCHEMA, "n": len(pairs), "brier": round(bs, 12),
            "climatology_brier": round(clim, 12), "brier_skill_score": round(bss, 12),
            "climatology_base_rate": round(sum(y for _, y in pairs) / len(pairs), 12),
            "bootstrap": bootstrap, "seed": seed, "confidence": confidence,
            "ci_low": round(lo, 12) if lo is not None else None,
            "ci_high": round(hi, 12) if hi is not None else None,
            "bootstrap_valid": len(vals)}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON/JSONL file, or '-' for stdin")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--confidence", type=float, default=0.95)
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = compute(ingest(text), args.bootstrap, args.seed, args.confidence)
    except (InputError, OSError) as e:
        print(f"brier_skill_cli: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Brier Skill Score: {result['brier_skill_score']} "
              f"({int(result['confidence'] * 100)}% CI [{result['ci_low']}, {result['ci_high']}])")
        print(f"n={result['n']} brier={result['brier']} "
              f"climatology_brier={result['climatology_brier']} "
              f"base_rate={result['climatology_base_rate']} "
              f"bootstrap={result['bootstrap']} seed={result['seed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
