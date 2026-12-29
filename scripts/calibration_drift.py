#!/usr/bin/env python3
"""Calibration drift: ECE + Brier for baseline vs candidate prediction runs.

Each input JSONL, one record per prediction:
  {"confidence": 0.8, "label": 1}
  (confidence aliases: prob/probability/p; label aliases: correct/ok/
  passed; label may be bool, 0/1, or true/false/yes/no/pass/fail strings.)

Per run (stdlib only): n, usable, skipped, accuracy, mean confidence,
Brier score (mean (p - label)^2), ECE over equal-width confidence bins
(--bins default 10; bin = min(int(p*bins), bins-1); ECE = sum over
non-empty bins of (n_bin/n) * |mean_conf - empirical_freq|).
Drift = candidate - baseline for ECE and Brier (negative = improved).
Exit 1 on missing file; exit 2 when --max-delta-ece / --max-delta-brier
set and the corresponding delta exceeds it; else 0.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "continuous/calibration-drift/v1"
_CONF_KEYS = ("confidence", "prob", "probability", "p")
_LABEL_KEYS = ("label", "correct", "ok", "passed")
_LABEL_STR = {"true": 1, "1": 1, "yes": 1, "pass": 1,
              "false": 0, "0": 0, "no": 0, "fail": 0}


def _parse(record: dict) -> tuple[float, int] | None:
    conf = next((record[k] for k in _CONF_KEYS if isinstance(record.get(k), (int, float))
                 and not isinstance(record.get(k), bool)), None)
    if conf is None or not 0.0 <= float(conf) <= 1.0:
        return None
    for key in _LABEL_KEYS:
        value = record.get(key)
        if isinstance(value, bool):
            return float(conf), int(value)
        if isinstance(value, (int, float)) and value in (0, 1):
            return float(conf), int(value)
        if isinstance(value, str) and value.lower() in _LABEL_STR:
            return float(conf), _LABEL_STR[value.lower()]
    return None


def metrics(records: list[dict], bins: int = 10) -> dict:
    pairs = [p for p in (_parse(r) for r in records) if p is not None]
    if not pairs:
        return {"n": 0, "usable": 0, "skipped": len(records), "accuracy": None,
                "mean_confidence": None, "brier": None, "ece": None}
    n = len(pairs)
    bins_data: dict[int, list[tuple[float, int]]] = {}
    for conf, label in pairs:
        bins_data.setdefault(min(int(conf * bins), bins - 1), []).append((conf, label))
    ece = sum((len(rows) / n) * abs(sum(c for c, _ in rows) / len(rows)
                                    - sum(y for _, y in rows) / len(rows))
              for rows in bins_data.values())
    return {
        "n": len(records), "usable": n, "skipped": len(records) - n,
        "accuracy": sum(y for _, y in pairs) / n,
        "mean_confidence": sum(c for c, _ in pairs) / n,
        "brier": sum((c - y) ** 2 for c, y in pairs) / n,
        "ece": ece,
    }


def compare(baseline: list[dict], candidate: list[dict], bins: int = 10) -> dict:
    base, cand = metrics(baseline, bins), metrics(candidate, bins)
    return {
        "schema": SCHEMA, "bins": bins,
        "baseline": base, "candidate": cand,
        "delta_ece": (cand["ece"] - base["ece"]) if base["ece"] is not None
                     and cand["ece"] is not None else None,
        "delta_brier": (cand["brier"] - base["brier"]) if base["brier"] is not None
                       and cand["brier"] is not None else None,
        "ece_improved": bool(base["ece"] is not None and cand["ece"] is not None
                             and cand["ece"] < base["ece"]),
        "brier_improved": bool(base["brier"] is not None and cand["brier"] is not None
                               and cand["brier"] < base["brier"]),
    }


def load_records(path: Path) -> list[dict]:
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Calibration drift: baseline vs candidate ECE/Brier")
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--json", action="store_true")
    p.add_argument("--bins", type=int, default=10)
    p.add_argument("--max-delta-ece", type=float, default=None)
    p.add_argument("--max-delta-brier", type=float, default=None)
    args = p.parse_args(argv)
    for path in (args.baseline, args.candidate):
        if not Path(path).is_file():
            print(f"missing file: {path}", file=sys.stderr)
            return 1
    result = compare(load_records(Path(args.baseline)),
                     load_records(Path(args.candidate)), bins=args.bins)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for name in ("baseline", "candidate"):
            m = result[name]
            print(f"{name}: usable={m['usable']} accuracy="
                  f"{m['accuracy']:.4f}" if m["accuracy"] is not None
                  else f"{name}: usable={m['usable']} accuracy=None")
            print(f"  brier={m['brier']:.4f} ece={m['ece']:.4f}"
                  if m["brier"] is not None else "  brier=None ece=None")
        for key in ("delta_ece", "delta_brier"):
            v = result[key]
            print(f"{key}: {v:+.4f}" if v is not None else f"{key}: None")
        print(f"ece_improved: {str(result['ece_improved']).lower()} "
              f"brier_improved: {str(result['brier_improved']).lower()}")
    if args.max_delta_ece is not None and result["delta_ece"] is not None \
            and result["delta_ece"] > args.max_delta_ece:
        return 2
    if args.max_delta_brier is not None and result["delta_brier"] is not None \
            and result["delta_brier"] > args.max_delta_brier:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
