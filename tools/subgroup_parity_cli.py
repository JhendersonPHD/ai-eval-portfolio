#!/usr/bin/env python3
"""Subgroup parity CLI: per-group precision / recall / FPR + bootstrap CIs.

Input CSV with a group column and binary true/predicted columns
(defaults: group, y_true, predicted; aliases auto-detected, override
with --group/--y-true/--pred). Emits per-group TP/FP/FN/TN, precision,
recall, FPR with percentile bootstrap CIs (resampled within group),
plus max-min disparity across groups per metric. Exit 0 ok, 2 bad
input. Stdlib only.
"""
import argparse, csv, io, json, random, sys
from pathlib import Path

SCHEMA = "l3-portfolio/subgroup-parity/v1"
GROUP_ALIASES = ("group", "subgroup", "slice", "stratum", "cohort", "segment")
TRUE_ALIASES = ("y_true", "label", "truth", "outcome", "actual", "gold", "y")
PRED_ALIASES = ("predicted", "pred", "prediction", "y_pred", "hat", "forecast")


class InputError(ValueError):
    pass


def _pick_col(fieldnames, aliases, flag, where):
    for a in aliases:
        if a in fieldnames:
            return a
    raise InputError(f"{where}: no column for {flag} (looked for {'/'.join(aliases)})")


def _binary(v, where):
    if isinstance(v, str) and v.strip().lower() in ("1", "true", "yes", "pass", "positive"):
        return 1
    if isinstance(v, str) and v.strip().lower() in ("0", "false", "no", "fail", "negative"):
        return 0
    raise InputError(f"{where}: binary value required, got {v!r}")


def ingest(text, group=None, y_true=None, pred=None):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise InputError("empty CSV")
    g = group or _pick_col(reader.fieldnames, GROUP_ALIASES, "group", "header")
    t = y_true or _pick_col(reader.fieldnames, TRUE_ALIASES, "y-true", "header")
    p = pred or _pick_col(reader.fieldnames, PRED_ALIASES, "pred", "header")
    groups = {}
    for ln, row in enumerate(reader, 2):
        if not any((v or "").strip() for v in row.values()):
            continue
        key = (row.get(g) or "").strip()
        if not key:
            raise InputError(f"line {ln}: empty group")
        groups.setdefault(key, []).append((_binary(row.get(t), f"line {ln} {t}"),
                                           _binary(row.get(p), f"line {ln} {p}")))
    if not groups:
        raise InputError("no data rows")
    return groups


def _metrics(pairs):
    tp = sum(1 for y, p in pairs if y == 1 and p == 1)
    fp = sum(1 for y, p in pairs if y == 0 and p == 1)
    fn = sum(1 for y, p in pairs if y == 1 and p == 0)
    tn = sum(1 for y, p in pairs if y == 0 and p == 0)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": len(pairs),
            "precision": round(tp / (tp + fp), 12) if tp + fp else None,
            "recall": round(tp / (tp + fn), 12) if tp + fn else None,
            "fpr": round(fp / (fp + tn), 12) if fp + tn else None}


def _ci(pairs, metric, bootstrap, seed, confidence):
    if len(pairs) < 2 or bootstrap < 1:
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(bootstrap):
        sample = [pairs[rng.randrange(len(pairs))] for _ in range(len(pairs))]
        v = _metrics(sample)[metric]
        if v is not None:
            vals.append(v)
    if not vals:
        return None
    vals.sort()
    alpha = (1.0 - confidence) / 2.0
    return [round(vals[max(0, int(alpha * len(vals)))], 12),
            round(vals[min(len(vals) - 1, int((1 - alpha) * len(vals)))], 12)]


def compute(groups, bootstrap=1000, seed=42, confidence=0.95):
    if not 0.0 < confidence < 1.0 or bootstrap < 1:
        raise InputError("--confidence in (0,1), --bootstrap >= 1")
    out_groups = {}
    for name in sorted(groups):
        m = _metrics(groups[name])
        for metric in ("precision", "recall", "fpr"):
            m[f"{metric}_ci"] = _ci(groups[name], metric, bootstrap, seed, confidence)
        out_groups[name] = m
    disparity = {}
    for metric in ("precision", "recall", "fpr"):
        vals = [(n, g[metric]) for n, g in out_groups.items() if g[metric] is not None]
        disparity[metric] = ({"max_group": max(vals, key=lambda x: x[1])[0],
                              "min_group": min(vals, key=lambda x: x[1])[0],
                              "max": max(v for _, v in vals), "min": min(v for _, v in vals),
                              "max_minus_min": round(max(v for _, v in vals) - min(v for _, v in vals), 12)}
                             if len(vals) >= 2 else None)
    return {"schema": SCHEMA, "bootstrap": bootstrap, "seed": seed,
            "confidence": confidence, "groups": out_groups, "disparity": disparity}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV file, or '-' for stdin")
    ap.add_argument("--group", help="group column name")
    ap.add_argument("--y-true", help="true-label column name")
    ap.add_argument("--pred", help="predicted-label column name")
    ap.add_argument("--bootstrap", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--confidence", type=float, default=0.95)
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = compute(ingest(text, args.group, args.y_true, args.pred),
                         args.bootstrap, args.seed, args.confidence)
    except (InputError, OSError) as e:
        print(f"subgroup_parity_cli: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for name, g in result["groups"].items():
            print(f"{name}: n={g['n']} precision={g['precision']} recall={g['recall']} fpr={g['fpr']}")
        for metric, d in result["disparity"].items():
            if d:
                print(f"{metric} disparity: {d['max_minus_min']} ({d['max_group']} {d['max']} vs {d['min_group']} {d['min']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
