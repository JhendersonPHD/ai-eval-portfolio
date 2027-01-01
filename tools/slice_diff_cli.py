#!/usr/bin/env python3
"""Per-slice accuracy deltas between baseline and candidate JSONL eval reports.

Each input is JSONL, one record per evaluated item:
  {"id": "ex-1", "slice": "adversarial", "correct": true}
or, without ``correct``, {"id": ..., "slice": ..., "predicted": ..., "gold": ...}
(correct iff predicted == gold, case/whitespace-insensitive for strings).
``correct`` accepts true/false, 1/0, "yes"/"no". ``slice`` is required.
Emits per-slice n, accuracy, delta (candidate - baseline), a normal-approx
95% CI for the delta, and a gain/regression/unchanged classification within
--tolerance. Slices present in only one report are reported as added/removed
(delta null). An overall (all-slices) row is included first.
Exit 0 no regressions, 1 >=1 regression, 2 bad input. Stdlib only.
"""
import argparse, json, math, sys
from collections import defaultdict
from pathlib import Path

SCHEMA = "l3-portfolio/slice-diff/v1"
_Z = 1.959963984540054


class InputError(ValueError):
    pass


def _correct(rec, where):
    if "correct" in rec:
        v = rec["correct"]
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v in (0, 1):
            return bool(v)
        if isinstance(v, str) and v.strip().lower() in ("true", "yes", "pass", "1"):
            return True
        if isinstance(v, str) and v.strip().lower() in ("false", "no", "fail", "0"):
            return False
        raise InputError(f"{where}: correct must be bool/0/1/yes/no, got {v!r}")
    if "predicted" in rec and "gold" in rec:
        p, g = rec["predicted"], rec["gold"]
        if isinstance(p, str) and isinstance(g, str):
            return " ".join(p.lower().split()) == " ".join(g.lower().split())
        return p == g
    raise InputError(f"{where}: need 'correct' or 'predicted'+'gold'")


def ingest(text, which):
    rows = defaultdict(list)  # slice -> [bool]
    ids = set()
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"{which} line {n}: invalid JSON: {e}") from e
        if not isinstance(rec, dict):
            raise InputError(f"{which} line {n}: object required")
        sl = rec.get("slice")
        if not isinstance(sl, str) or not sl.strip():
            raise InputError(f"{which} line {n}: non-empty slice required")
        if "id" in rec:
            if rec["id"] in ids:
                raise InputError(f"{which} line {n}: duplicate id {rec['id']!r}")
            ids.add(rec["id"])
        rows[sl.strip()].append(_correct(rec, f"{which} line {n}"))
    if not rows:
        raise InputError(f"{which}: no records")
    return dict(rows)


def _acc(vals):
    return (len(vals), sum(vals), sum(vals) / len(vals) if vals else 0.0)


def _delta_ci(p1, n1, p2, n2):
    if not n1 or not n2:
        return None
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    d = p2 - p1
    return [d - _Z * se, d + _Z * se]


def _row(slice_, base, cand, tolerance):
    nb, kb, ab = _acc(base) if base else (0, 0, None)
    nc, kc, ac = _acc(cand) if cand else (0, 0, None)
    if base is None or cand is None:
        return {"slice": slice_, "status": "removed" if base else "added",
                "n_baseline": nb, "correct_baseline": kb, "accuracy_baseline": ab,
                "n_candidate": nc, "correct_candidate": kc, "accuracy_candidate": ac,
                "delta": None, "delta_ci95": None, "classification": "added" if not base else "removed"}
    delta = ac - ab
    cls = "unchanged" if abs(delta) <= tolerance else ("gain" if delta > 0 else "regression")
    return {"slice": slice_, "status": "common", "n_baseline": nb, "correct_baseline": kb,
            "accuracy_baseline": ab, "n_candidate": nc, "correct_candidate": kc,
            "accuracy_candidate": ac, "delta": delta, "delta_ci95": _delta_ci(ab, nb, ac, nc),
            "classification": cls}


def compute(base, cand, tolerance=0.0, min_n=1):
    if tolerance < 0:
        raise InputError("--tolerance must be >= 0")
    if min_n < 1:
        raise InputError("--min-n must be >= 1")
    rows = []
    for sl in sorted(set(base) | set(cand)):
        b, c = base.get(sl), cand.get(sl)
        if b is not None and len(b) < min_n or c is not None and len(c) < min_n:
            continue
        rows.append(_row(sl, b, c, tolerance))
    all_b = [v for vals in base.values() for v in vals]
    all_c = [v for vals in cand.values() for v in vals]
    rows.insert(0, _row("ALL", all_b, all_c, tolerance))
    return {"schema": SCHEMA, "tolerance": tolerance, "min_n": min_n,
            "n_slices": len(rows) - 1, "regressions": [r["slice"] for r in rows if r["classification"] == "regression"],
            "rows": rows}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("baseline", help="baseline JSONL eval report")
    ap.add_argument("candidate", help="candidate JSONL eval report")
    ap.add_argument("--tolerance", type=float, default=0.0)
    ap.add_argument("--min-n", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--csv", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        base = ingest(Path(args.baseline).read_text(), "baseline")
        cand = ingest(Path(args.candidate).read_text(), "candidate")
        result = compute(base, cand, args.tolerance, args.min_n)
    except (InputError, OSError) as e:
        print(f"slice_diff: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    elif args.csv:
        print("slice,status,n_baseline,accuracy_baseline,n_candidate,accuracy_candidate,delta,classification")
        for r in result["rows"]:
            print(f"{r['slice']},{r['status']},{r['n_baseline']},{r['accuracy_baseline']},{r['n_candidate']},"
                  f"{r['accuracy_candidate']},{r['delta']},{r['classification']}")
    else:
        for r in result["rows"]:
            print(f"{r['slice']}: {r['classification']} baseline={r['accuracy_baseline']} "
                  f"(n={r['n_baseline']}) candidate={r['accuracy_candidate']} (n={r['n_candidate']}) "
                  f"delta={r['delta']}")
    return 1 if result["regressions"] else 0


if __name__ == "__main__":
    sys.exit(main())
