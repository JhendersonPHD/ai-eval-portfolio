#!/usr/bin/env python3
"""Structured diff between two local model-card JSON files (stdlib only).

Card schema (both files must be JSON objects):

    {"name": "...", "version": "...",
     "metrics": {"accuracy": 0.84, "latency_ms": {"value": 120, "unit": "ms"}},
     "limitations": ["string", ...]}

Metric values are numbers (bools rejected) or ``{"value": number,
"unit": str}``. Reports metric added/removed/changed/unchanged with
absolute delta and percent change (when the old value is non-zero),
limitation added/removed (order-insensitive, exact string match), and
``name``/``version`` changes. Deterministic: sorted by metric name.

Usage:
    python3 tools/model_card_diff.py OLD.json NEW.json [--json]
        [--tolerance 0.0]
Exit 0 identical, 1 differ, 2 bad input.
"""
import argparse
import json
import sys
from pathlib import Path

_IDENTITY = ("name", "version")


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def load_card(path):
    """Return a validated model card dict from a JSON file."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise ValueError(f"{path}: card must be a JSON object")
    metrics = doc.get("metrics", {})
    if not isinstance(metrics, dict):
        raise ValueError(f"{path}: metrics must be an object")
    for key, value in metrics.items():
        if _is_number(value):
            continue
        if isinstance(value, dict) and _is_number(value.get("value")) \
                and isinstance(value.get("unit", ""), str):
            continue
        raise ValueError(f"{path}: metric {key!r} must be a number or {{value, unit}}")
    limitations = doc.get("limitations", [])
    if not isinstance(limitations, list) or not all(isinstance(x, str) and x for x in limitations):
        raise ValueError(f"{path}: limitations must be a list of non-empty strings")
    return doc


def _metric_value(entry):
    return entry["value"] if isinstance(entry, dict) else entry


def diff_cards(old, new, tolerance=0.0):
    """Return a structured diff dict between two validated cards."""
    identity = {}
    for key in _IDENTITY:
        if old.get(key) != new.get(key):
            identity[key] = {"old": old.get(key), "new": new.get(key)}
    old_m, new_m = old.get("metrics", {}), new.get("metrics", {})
    metrics = []
    for key in sorted(set(old_m) | set(new_m)):
        if key not in old_m:
            metrics.append({"metric": key, "status": "added", "old": None,
                            "new": _metric_value(new_m[key]), "delta": None, "pct_change": None})
        elif key not in new_m:
            metrics.append({"metric": key, "status": "removed", "old": _metric_value(old_m[key]),
                            "new": None, "delta": None, "pct_change": None})
        else:
            ov, nv = _metric_value(old_m[key]), _metric_value(new_m[key])
            if abs(nv - ov) <= tolerance:
                metrics.append({"metric": key, "status": "unchanged", "old": ov, "new": nv,
                                "delta": nv - ov, "pct_change": None})
            else:
                metrics.append({"metric": key, "status": "changed", "old": ov, "new": nv,
                                "delta": nv - ov,
                                "pct_change": (nv - ov) / ov * 100 if ov else None})
    old_l, new_l = set(old.get("limitations", [])), set(new.get("limitations", []))
    return {"identity": identity, "metrics": metrics,
            "limitations_added": sorted(new_l - old_l),
            "limitations_removed": sorted(old_l - new_l),
            "identical": not identity and not any(m["status"] != "unchanged" for m in metrics)
                          and not (new_l ^ old_l)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("old", help="baseline model-card JSON")
    ap.add_argument("new", help="candidate model-card JSON")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tolerance", type=float, default=0.0,
                    help="absolute tolerance for unchanged metrics (default 0.0)")
    args = ap.parse_args(argv)
    try:
        old, new = load_card(args.old), load_card(args.new)
    except ValueError as exc:
        print(f"model_card_diff: {exc}", file=sys.stderr)
        return 2
    report = diff_cards(old, new, tolerance=args.tolerance)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for key, change in report["identity"].items():
            print(f"{key}: {change['old']!r} -> {change['new']!r}")
        for m in report["metrics"]:
            if m["status"] == "unchanged":
                print(f"{m['metric']}: unchanged ({m['old']})")
            elif m["status"] in ("added", "removed"):
                print(f"{m['metric']}: {m['status']} ({m.get('new', m.get('old'))})")
            else:
                pct = f" ({m['pct_change']:+.2f}%)" if m["pct_change"] is not None else ""
                print(f"{m['metric']}: {m['old']} -> {m['new']} (delta {m['delta']:+g}{pct})")
        for item in report["limitations_added"]:
            print(f"limitation added: {item}")
        for item in report["limitations_removed"]:
            print(f"limitation removed: {item}")
        if report["identical"]:
            print("identical")
    return 0 if report["identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
