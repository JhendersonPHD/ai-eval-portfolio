#!/usr/bin/env python3
"""Paired McNemar test: two models on the same items.

Input CSV with a true label and two prediction columns (defaults:
y_true, pred_a, pred_b; aliases auto-detected, override with
--y-true/--pred-a/--pred-b). Discordant pairs: b = A correct, B wrong;
c = A wrong, B correct. Exact two-sided p from Binomial(b+c, 0.5)
(nearest-tail doubling, capped at 1), plus continuity-corrected
chi-square statistic, odds ratio b/c, and per-model accuracy.
Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, csv, io, json, math, sys
from pathlib import Path

SCHEMA = "l3-portfolio/mcnemar/v1"
TRUE_ALIASES = ("y_true", "label", "truth", "outcome", "actual", "gold", "y")
A_ALIASES = ("pred_a", "model_a", "a_pred", "pred1", "model1")
B_ALIASES = ("pred_b", "model_b", "b_pred", "pred2", "model2")


class InputError(ValueError):
    pass


def _pick(fieldnames, aliases, flag):
    for a in aliases:
        if a in fieldnames:
            return a
    raise InputError(f"no column for {flag} (looked for {'/'.join(aliases)})")


def _binary(v, where):
    if isinstance(v, str) and v.strip().lower() in ("1", "true", "yes", "pass", "positive"):
        return 1
    if isinstance(v, str) and v.strip().lower() in ("0", "false", "no", "fail", "negative"):
        return 0
    raise InputError(f"{where}: binary value required, got {v!r}")


def ingest(text, y_true=None, pred_a=None, pred_b=None):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise InputError("empty CSV")
    t = y_true or _pick(reader.fieldnames, TRUE_ALIASES, "y-true")
    a = pred_a or _pick(reader.fieldnames, A_ALIASES, "pred-a")
    b = pred_b or _pick(reader.fieldnames, B_ALIASES, "pred-b")
    rows = []
    for ln, row in enumerate(reader, 2):
        if not any((v or "").strip() for v in row.values()):
            continue
        rows.append((_binary(row.get(t), f"line {ln} {t}"),
                     _binary(row.get(a), f"line {ln} {a}"),
                     _binary(row.get(b), f"line {ln} {b}")))
    if not rows:
        raise InputError("no data rows")
    return rows


def compute(rows, alpha=0.05):
    if not 0.0 < alpha < 1.0:
        raise InputError("--alpha in (0,1)")
    b = sum(1 for y, pa, pb in rows if pa == y and pb != y)
    c = sum(1 for y, pa, pb in rows if pa != y and pb == y)
    both = sum(1 for y, pa, pb in rows if pa == y and pb == y)
    neither = sum(1 for y, pa, pb in rows if pa != y and pb != y)
    n = b + c
    if n == 0:
        p_exact, chi2 = 1.0, 0.0
    else:
        tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n
        p_exact = min(1.0, 2 * tail)
        chi2 = (abs(b - c) - 1) ** 2 / n if abs(b - c) > 1 else 0.0
    return {"schema": SCHEMA, "n": len(rows), "both_correct": both, "neither_correct": neither,
            "b_a_correct_b_wrong": b, "c_a_wrong_b_correct": c, "discordant": n,
            "p_exact": round(p_exact, 12), "chi2_cc": round(chi2, 12),
            "odds_ratio": round(b / c, 12) if c else (float("inf") if b else None),
            "accuracy_a": round(sum(1 for y, pa, _ in rows if pa == y) / len(rows), 12),
            "accuracy_b": round(sum(1 for y, _, pb in rows if pb == y) / len(rows), 12),
            "alpha": alpha, "significant": p_exact < alpha}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV file, or '-' for stdin")
    ap.add_argument("--y-true", help="true-label column name")
    ap.add_argument("--pred-a", help="model A prediction column")
    ap.add_argument("--pred-b", help="model B prediction column")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = compute(ingest(text, args.y_true, args.pred_a, args.pred_b), args.alpha)
    except (InputError, OSError) as e:
        print(f"mcnemar_cli: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"n={result['n']} b={result['b_a_correct_b_wrong']} c={result['c_a_wrong_b_correct']} "
              f"p_exact={result['p_exact']} chi2_cc={result['chi2_cc']} "
              f"acc_a={result['accuracy_a']} acc_b={result['accuracy_b']} significant={result['significant']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
