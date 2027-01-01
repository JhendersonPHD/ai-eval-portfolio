#!/usr/bin/env python3
"""Prompt perturbation stability: label-flip rates across paraphrased prompts.

Input JSONL, one record per (group, variant):
  {"group_id": "...", "variant": "baseline"|"paraphrase-1"|..., "prompt": "...", "label": "..."}
Exactly one baseline per group is required; every other variant is a
perturbation of it. A variant flips when its label differs from the
baseline label (case/whitespace-insensitive). Reports per-group flip
rate and stability (1 - flip rate), per-variant flip rates, and the
overall flip rate with a Wilson 95% CI over all perturbation rows.
Exit 0 stable, 1 any group flip rate > --max-flip-rate (default 0.25),
2 bad input. Stdlib only.
"""
import argparse, json, math, sys
from collections import defaultdict
from pathlib import Path

SCHEMA = "l3-portfolio/perturb-stab/v1"


class InputError(ValueError):
    pass


def ingest(text):
    groups = defaultdict(list)
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"line {n}: invalid JSON: {e}") from e
        if not isinstance(rec, dict):
            raise InputError(f"line {n}: object required")
        gid, variant, label = rec.get("group_id"), rec.get("variant"), rec.get("label")
        if not all(isinstance(x, str) and x.strip() for x in (gid, variant, label)):
            raise InputError(f"line {n}: non-empty group_id, variant, label required")
        if not isinstance(rec.get("prompt"), str) or not rec["prompt"].strip():
            raise InputError(f"line {n}: non-empty prompt required")
        groups[gid].append({"variant": variant.strip(), "label": label.strip(),
                            "prompt": rec["prompt"]})
    if not groups:
        raise InputError("no records")
    for gid, rows in groups.items():
        variants = [r["variant"] for r in rows]
        if len(variants) != len(set(variants)):
            raise InputError(f"{gid}: duplicate variant")
        if variants.count("baseline") != 1:
            raise InputError(f"{gid}: exactly one baseline required, got {variants.count('baseline')}")
        if len(rows) < 2:
            raise InputError(f"{gid}: at least one perturbation required")
    return dict(groups)


def _wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def _norm(label):
    return " ".join(label.lower().split())


def compute(groups, max_flip_rate=0.25):
    if not 0.0 <= max_flip_rate <= 1.0:
        raise InputError("--max-flip-rate must be in [0, 1]")
    per_group, per_variant = [], {}
    total_flips = total_pert = 0
    for gid in sorted(groups):
        rows = groups[gid]
        base = next(r for r in rows if r["variant"] == "baseline")
        flips = 0
        for r in rows:
            if r["variant"] == "baseline":
                continue
            flipped = _norm(r["label"]) != _norm(base["label"])
            flips += flipped
            v = per_variant.setdefault(r["variant"], {"flips": 0, "n": 0})
            v["flips"] += flipped; v["n"] += 1
        n = len(rows) - 1
        total_flips += flips; total_pert += n
        per_group.append({"group_id": gid, "baseline_label": base["label"],
                          "n_perturbations": n, "flips": flips,
                          "flip_rate": flips / n, "stability": 1 - flips / n,
                          "unstable": flips / n > max_flip_rate})
    ci = _wilson(total_flips, total_pert)
    return {"schema": SCHEMA, "max_flip_rate": max_flip_rate,
            "n_groups": len(per_group), "n_perturbations": total_pert,
            "flips": total_flips, "flip_rate": total_flips / total_pert,
            "stability": 1 - total_flips / total_pert,
            "flip_rate_wilson95": list(ci),
            "per_group": per_group,
            "per_variant": {k: {**v, "flip_rate": v["flips"] / v["n"]}
                            for k, v in sorted(per_variant.items())},
            "unstable_groups": [g["group_id"] for g in per_group if g["unstable"]]}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL file, or - for stdin")
    ap.add_argument("--max-flip-rate", type=float, default=0.25)
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        result = compute(ingest(text), args.max_flip_rate)
    except (InputError, OSError) as e:
        print(f"perturb_stab: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"groups={result['n_groups']} perturbations={result['n_perturbations']} "
              f"flips={result['flips']} flip_rate={result['flip_rate']:.3f} "
              f"stability={result['stability']:.3f} unstable={result['unstable_groups']}")
        for g in result["per_group"]:
            print(f"  {g['group_id']}: {g['flips']}/{g['n_perturbations']} "
                  f"flip_rate={g['flip_rate']:.3f} baseline={g['baseline_label']!r}")
    return 1 if result["unstable_groups"] else 0


if __name__ == "__main__":
    sys.exit(main())
