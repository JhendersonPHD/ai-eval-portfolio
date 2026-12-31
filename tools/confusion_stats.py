#!/usr/bin/env python3
"""Precision/recall/F1/MCC macro+micro stats from JSONL predictions (stdlib).

Reads JSONL rows with a truth field (``--truth``, default ``class``) and a
prediction field (``--pred``, default ``verdict``). ``--pred-map`` takes a
JSON object remapping prediction values to truth labels (e.g.
``'{"SAME": "positive", "DIFFERENT": "negative", "CLOSE": "negative"}'``).
Reports per-class precision/recall/F1/support, macro averages (unweighted
mean over labels present in truth or predictions), micro averages from
global TP/FP/FN, multiclass Matthews correlation coefficient (Gorodkin),
and accuracy. Zero-division yields ``None`` instead of a fake 0.0.

Usage:
    python3 tools/confusion_stats.py RUN.jsonl [--truth class] [--pred verdict]
        [--pred-map '{"SAME": "positive"}'] [--json]
Exit 0 ok, 2 bad input.
"""
import argparse
import json
import math
import sys
from pathlib import Path


class StatsError(ValueError):
    """Bad input: missing field, bad JSON, empty file."""


def load_pairs(path, truth="class", pred="verdict", pred_map=None):
    """Return [(truth_label, pred_label)] for every row in a JSONL file."""
    pairs = []
    for lineno, line in enumerate(Path(path).read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise StatsError(f"{path}:{lineno}: bad JSON: {exc}") from None
        if not isinstance(row, dict) or truth not in row or pred not in row:
            raise StatsError(f"{path}:{lineno}: missing {truth!r} or {pred!r}")
        if row[truth] is None or row[pred] is None:
            raise StatsError(f"{path}:{lineno}: null {truth!r} or {pred!r}")
        mapped = pred_map.get(row[pred], row[pred]) if pred_map else row[pred]
        pairs.append((str(row[truth]), str(mapped)))
    if not pairs:
        raise StatsError(f"{path}: no rows")
    return pairs


def _ratio(num, den):
    return num / den if den else None


def _f1(precision, recall):
    if precision is None or recall is None or precision + recall == 0:
        return None
    return 2 * precision * recall / (precision + recall)


def compute_stats(pairs):
    """Compute per-class, macro, micro, MCC and accuracy from (truth, pred)."""
    labels = sorted({t for t, _ in pairs} | {p for _, p in pairs})
    counts = {t: {p: 0 for p in labels} for t in labels}
    for truth, pred in pairs:
        counts[truth][pred] += 1
    per_class = {}
    for label in labels:
        tp = counts[label][label]
        fp = sum(counts[t][label] for t in labels if t != label)
        fn = sum(counts[label][p] for p in labels if p != label)
        support = sum(counts[label].values())
        precision = _ratio(tp, tp + fp)
        recall = _ratio(tp, tp + fn)
        per_class[label] = {"precision": precision, "recall": recall,
                            "f1": _f1(precision, recall), "support": support,
                            "tp": tp, "fp": fp, "fn": fn}
    def _mean(key):
        values = [c[key] for c in per_class.values() if c[key] is not None]
        return sum(values) / len(values) if values else None
    macro = {"precision": _mean("precision"), "recall": _mean("recall"),
             "f1": _mean("f1")}
    tp = sum(c["tp"] for c in per_class.values())
    fp = sum(c["fp"] for c in per_class.values())
    fn = sum(c["fn"] for c in per_class.values())
    micro = {"precision": _ratio(tp, tp + fp), "recall": _ratio(tp, tp + fn)}
    micro["f1"] = _f1(micro["precision"], micro["recall"])
    # Multiclass MCC (Gorodkin): (c*s - sum_k p_k*t_k) / sqrt((s^2 - sum p_k^2)(s^2 - sum t_k^2))
    total = len(pairs)
    correct = sum(counts[l][l] for l in labels)
    pred_totals = {l: sum(counts[t][l] for t in labels) for l in labels}
    true_totals = {l: sum(counts[l].values()) for l in labels}
    numerator = correct * total - sum(pred_totals[l] * true_totals[l] for l in labels)
    denom = math.sqrt((total ** 2 - sum(v ** 2 for v in pred_totals.values()))
                      * (total ** 2 - sum(v ** 2 for v in true_totals.values())))
    mcc = numerator / denom if denom else None
    return {"n": total, "labels": labels, "confusion": counts,
            "per_class": per_class, "macro": macro, "micro": micro,
            "mcc": mcc, "accuracy": _ratio(correct, total)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="JSONL predictions")
    ap.add_argument("--truth", default="class")
    ap.add_argument("--pred", default="verdict")
    ap.add_argument("--pred-map", help="JSON object mapping pred values to truth labels")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        pred_map = json.loads(args.pred_map) if args.pred_map else None
        if pred_map is not None and not isinstance(pred_map, dict):
            raise StatsError("--pred-map must be a JSON object")
        stats = compute_stats(load_pairs(args.file, args.truth, args.pred, pred_map))
    except (OSError, StatsError, json.JSONDecodeError) as exc:
        print(f"confusion_stats: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(stats, indent=2, sort_keys=True))
    else:
        print(f"n={stats['n']} accuracy={stats['accuracy']} mcc={stats['mcc']}")
        print(f"  macro: {stats['macro']}")
        print(f"  micro: {stats['micro']}")
        for label, c in stats["per_class"].items():
            print(f"  {label}: precision={c['precision']} recall={c['recall']} "
                  f"f1={c['f1']} support={c['support']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
