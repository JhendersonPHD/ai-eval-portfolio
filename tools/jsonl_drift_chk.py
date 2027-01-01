#!/usr/bin/env python3
"""Eval JSONL schema-drift check: baseline vs candidate.

Compares top-level fields across two JSONL files: presence rate, JSON
type distribution (bool distinct from number), and null rate. A field
drifts when its non-null type set changes or its null rate moves by
more than --max-null-delta. Added/removed fields drift unless
--allow-added / --allow-removed. Exit 0 no drift, 1 drift, 2 bad input.
Stdlib only.
"""
import argparse, json, sys
from pathlib import Path

SCHEMA = "l3-portfolio/jsonl-drift/v1"


class InputError(ValueError):
    pass


def _type_name(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    return "object"


def load_jsonl(text, name):
    rows = []
    for ln, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"{name} line {ln}: bad JSON: {e}")
        if not isinstance(row, dict):
            raise InputError(f"{name} line {ln}: row not an object")
        rows.append(row)
    if not rows:
        raise InputError(f"{name}: no rows")
    return rows


def _profile(rows):
    stats = {}
    for row in rows:
        for field, value in row.items():
            s = stats.setdefault(field, {"present": 0, "types": {}, "nulls": 0})
            s["present"] += 1
            t = _type_name(value)
            s["types"][t] = s["types"].get(t, 0) + 1
            if t == "null":
                s["nulls"] += 1
    for s in stats.values():
        s["null_rate"] = round(s["nulls"] / s["present"], 12)
    return stats


def compare(base_rows, cand_rows, max_null_delta=0.1, allow_added=False, allow_removed=False):
    base, cand = _profile(base_rows), _profile(cand_rows)
    fields = []
    for field in sorted(set(base) | set(cand)):
        b, c = base.get(field), cand.get(field)
        if b is None:
            fields.append({"field": field, "status": "added", "drift": not allow_added,
                           "candidate": c, "baseline": None})
        elif c is None:
            fields.append({"field": field, "status": "removed", "drift": not allow_removed,
                           "candidate": None, "baseline": b})
        else:
            b_types = {t for t in b["types"] if t != "null"}
            c_types = {t for t in c["types"] if t != "null"}
            delta = round(c["null_rate"] - b["null_rate"], 12)
            fields.append({"field": field, "status": "changed" if b_types != c_types or abs(delta) > max_null_delta else "ok",
                           "drift": b_types != c_types or abs(delta) > max_null_delta,
                           "baseline": b, "candidate": c,
                           "baseline_types": sorted(b_types), "candidate_types": sorted(c_types),
                           "null_rate_delta": delta})
    drifted = [f for f in fields if f["drift"]]
    return {"schema": SCHEMA, "baseline_rows": len(base_rows), "candidate_rows": len(cand_rows),
            "max_null_delta": max_null_delta, "fields": fields, "drifted": drifted,
            "n_drifted": len(drifted), "ok": not drifted}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    ap.add_argument("--max-null-delta", type=float, default=0.1)
    ap.add_argument("--allow-added", action="store_true")
    ap.add_argument("--allow-removed", action="store_true")
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if not 0.0 <= args.max_null_delta <= 1.0:
        print("jsonl_drift_chk: --max-null-delta in [0,1]", file=sys.stderr)
        return 2
    try:
        base = load_jsonl(Path(args.baseline).read_text(encoding="utf-8-sig"), "baseline")
        cand = load_jsonl(Path(args.candidate).read_text(encoding="utf-8-sig"), "candidate")
        result = compare(base, cand, args.max_null_delta, args.allow_added, args.allow_removed)
    except (InputError, OSError) as e:
        print(f"jsonl_drift_chk: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"drifted {result['n_drifted']}/{len(result['fields'])} fields "
              f"(baseline {result['baseline_rows']} rows, candidate {result['candidate_rows']} rows)")
        for f in result["drifted"]:
            print(f"  {f['field']}: {f['status']}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
