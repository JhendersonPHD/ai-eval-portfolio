#!/usr/bin/env python3
"""Paired rank stability: Kendall tau-b across bootstrap resamples.

Pure Python, stdlib only. Input JSONL (or a JSON array) of
``{"item": ..., "score": ...}`` records (aliases ``name``/``id``/``model``
for the item, ``value``/``rating`` for the score). Items are ranked by
mean score (rank 1 = highest, ties share the average rank). Each
bootstrap resample draws records with replacement, recomputes the
ranking, and records Kendall tau-b against the original ranking
(ties handled in the tau-b denominator). Per item it reports the
original rank, bootstrap mean rank, percentile rank CI at
``--level`` (default 95), and the fraction of resamples in the top
``--top-k`` (default 3). Resamples missing any item are skipped.

Schema ``l3-portfolio/rank-stability/v1``. ``--out`` writes the JSON
report (stdout default). Exit 0 ok, 2 bad input/params.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/rank-stability/v1"


def parse_records(data):
    """Normalize JSON/JSONL text to [(item, score)] or raise ValueError."""
    text = data.strip()
    if not text:
        raise ValueError("empty input")
    if text.startswith("["):
        raw = json.loads(text)
        if not isinstance(raw, list):
            raise ValueError("JSON input must be an array")
    else:
        raw = [json.loads(line) for line in text.splitlines() if line.strip()]
    records = []
    for rec in raw:
        if not isinstance(rec, dict):
            raise ValueError("each record must be an object")
        item = next((rec[k] for k in ("item", "name", "id", "model") if k in rec), None)
        score = next((rec[k] for k in ("score", "value", "rating") if k in rec), None)
        if not isinstance(item, str) or not item:
            raise ValueError("item must be a non-empty string")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
            raise ValueError("score must be a finite number")
        records.append((item, float(score)))
    if not records:
        raise ValueError("no records")
    if len({item for item, _ in records}) < 2:
        raise ValueError("need at least 2 distinct items")
    return records


def mean_scores(records):
    totals, counts = {}, {}
    for item, score in records:
        totals[item] = totals.get(item, 0.0) + score
        counts[item] = counts.get(item, 0) + 1
    return {item: totals[item] / counts[item] for item in totals}


def rank_items(scores):
    """Rank 1 = highest mean; tied means share the average rank."""
    ordered = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    ranks = {}
    i = 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1][1] == ordered[i][1]:
            j += 1
        average = (i + 1 + j + 1) / 2.0  # 1-based ranks i+1..j+1
        for k in range(i, j + 1):
            ranks[ordered[k][0]] = average
        i = j + 1
    return ranks


def kendall_tau_b(ranks_a, ranks_b):
    """Tau-b between two rank dicts over the same items; None if undefined."""
    items = sorted(ranks_a)
    concordant = discordant = ties_a = ties_b = 0
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            da = ranks_a[items[i]] - ranks_a[items[j]]
            db = ranks_b[items[i]] - ranks_b[items[j]]
            if da == 0 and db == 0:
                continue
            if da == 0:
                ties_a += 1
            elif db == 0:
                ties_b += 1
            elif (da > 0) == (db > 0):
                concordant += 1
            else:
                discordant += 1
    denom = math.sqrt((concordant + discordant + ties_a) * (concordant + discordant + ties_b))
    return (concordant - discordant) / denom if denom else None


def _percentile(sorted_values, q):
    if not sorted_values:
        return None
    pos = q * (len(sorted_values) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_values[lo] if lo == hi else sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def build_report(records, resamples=1000, seed=42, level=95, top_k=3):
    if resamples < 1 or not 0 < level < 100 or top_k < 1:
        raise ValueError("need --resamples >= 1, 0 < --level < 100, --top-k >= 1")
    original = rank_items(mean_scores(records))
    items = sorted(original)
    rng = random.Random(seed)
    taus, boot_ranks = [], {item: [] for item in items}
    used = 0
    for _ in range(resamples):
        sample = [records[rng.randrange(len(records))] for _ in range(len(records))]
        if {item for item, _ in sample} != set(items):
            continue
        boot = rank_items(mean_scores(sample))
        tau = kendall_tau_b(original, boot)
        if tau is None:
            continue
        used += 1
        taus.append(tau)
        for item in items:
            boot_ranks[item].append(boot[item])
    if used == 0:
        raise ValueError("no usable bootstrap resamples")
    alpha = (100 - level) / 2 / 100
    item_rows = []
    for item in sorted(original, key=lambda name: (original[name], name)):
        values = sorted(boot_ranks[item])
        item_rows.append({"item": item, "original_rank": original[item],
                          "bootstrap_mean_rank": sum(values) / len(values) if values else None,
                          "rank_ci_low": _percentile(values, alpha),
                          "rank_ci_high": _percentile(values, 1 - alpha),
                          "top_k_probability": (sum(1 for r in values if r <= top_k) / len(values)
                                                if values else None)})
    sorted_taus = sorted(taus)
    return {"schema": SCHEMA, "n": len(records), "n_items": len(items),
            "resamples": resamples, "resamples_used": used, "seed": seed,
            "level": level, "top_k": top_k,
            "tau_mean": sum(taus) / len(taus),
            "tau_ci_low": _percentile(sorted_taus, alpha),
            "tau_ci_high": _percentile(sorted_taus, 1 - alpha),
            "tau_fraction_ge_0_9": sum(1 for t in taus if t >= 0.9) / len(taus),
            "items": item_rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL/JSON file of {item, score} records")
    ap.add_argument("--resamples", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--level", type=float, default=95.0)
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        records = parse_records(Path(args.input).read_text(encoding="utf-8"))
        report = build_report(records, resamples=args.resamples, seed=args.seed,
                              level=args.level, top_k=args.top_k)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"rank_stability_cli: {exc}", file=sys.stderr)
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
