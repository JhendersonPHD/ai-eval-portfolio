#!/usr/bin/env python3
"""Metric range sanity lint: percentages in 0-100, ordered min/median/max.

Pure Python, stdlib only. Walks any JSON document recursively and checks:

* Percentage leaves -- numeric values (or ``"104%"``-style strings) under
  keys ending in ``_pct`` / ``_percent`` (or exactly ``pct`` / ``percent``)
  must lie in [0, 100] inclusive.
* Ordered triples -- any object carrying ``min`` / ``median`` / ``max``
  (aliases ``min_value`` / ``p50`` / ``max_value``) must satisfy
  ``min <= median <= max``; a ``min``/``max`` pair without a median must
  satisfy ``min <= max``.
* Low/high pairs -- sibling ``<prefix>_low`` / ``<prefix>_high`` keys
  (e.g. ``ci_low_pct`` / ``ci_high_pct``) must satisfy ``low <= high``.

Non-numeric values under those keys are reported as ``non_numeric``.
Booleans are not numbers here. Emits schema
``l3-portfolio/metric-range-sanity/v1`` with a flat ``issues`` list
(``path``, ``kind``, ``detail``) and counts by kind. ``--out`` writes the
JSON report (stdout default). Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/metric-range-sanity/v1"
_MIN_KEYS = ("min", "min_value")
_MEDIAN_KEYS = ("median", "p50")
_MAX_KEYS = ("max", "max_value")


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _pct_value(value):
    """Return the numeric percent for a number or 'NN%' string, else None."""
    if _is_number(value):
        return float(value)
    if isinstance(value, str) and value.strip().endswith("%"):
        try:
            return float(value.strip()[:-1])
        except ValueError:
            return None
    return None


def _is_pct_key(key):
    lowered = key.lower()
    return lowered in ("pct", "percent") or lowered.endswith(("_pct", "_percent"))


def _first_present(obj, keys):
    for key in keys:
        if key in obj:
            return key, obj[key]
    return None, None


def _check_triple(obj, path, issues):
    min_key, min_val = _first_present(obj, _MIN_KEYS)
    med_key, med_val = _first_present(obj, _MEDIAN_KEYS)
    max_key, max_val = _first_present(obj, _MAX_KEYS)
    if min_key is None and max_key is None:
        return
    for key, val in ((min_key, min_val), (med_key, med_val), (max_key, max_val)):
        if key is not None and not _is_number(val):
            issues.append({"path": f"{path}.{key}", "kind": "non_numeric",
                           "detail": f"{key} is not numeric: {val!r}"})
    if min_key is not None and max_key is not None and _is_number(min_val) and _is_number(max_val):
        if min_val > max_val:
            issues.append({"path": path, "kind": "inverted_min_max",
                           "detail": f"min {min_val} > max {max_val}"})
    if med_key is not None and _is_number(med_val):
        if _is_number(min_val) and med_val < min_val:
            issues.append({"path": path, "kind": "median_below_min",
                           "detail": f"median {med_val} < min {min_val}"})
        if _is_number(max_val) and med_val > max_val:
            issues.append({"path": path, "kind": "median_above_max",
                           "detail": f"median {med_val} > max {max_val}"})


def _check_low_high(obj, path, issues):
    lowered = {key.lower(): key for key in obj}
    for low_key in list(lowered):
        if "_low" not in low_key:
            continue
        prefix, suffix = low_key.split("_low", 1)
        high_key = prefix + "_high" + suffix
        if high_key not in lowered:
            continue
        low_val, high_val = obj[lowered[low_key]], obj[lowered[high_key]]
        if low_val is None or high_val is None:
            continue  # unmeasured (e.g. zero-trial suite) -- not an ordering claim
        if not (_is_number(low_val) and _is_number(high_val)):
            issues.append({"path": path, "kind": "non_numeric",
                           "detail": f"{low_key}/{high_key} not both numeric: "
                                     f"{low_val!r}/{high_val!r}"})
        elif low_val > high_val:
            issues.append({"path": path, "kind": "inverted_low_high",
                           "detail": f"{low_key} {low_val} > {high_key} {high_val}"})


def _walk(node, path, issues):
    if isinstance(node, dict):
        _check_triple(node, path, issues)
        _check_low_high(node, path, issues)
        for key, value in node.items():
            child = f"{path}.{key}" if path else key
            if _is_pct_key(key) and value is not None:
                pct = _pct_value(value)
                if pct is None:
                    issues.append({"path": child, "kind": "non_numeric",
                                   "detail": f"percentage not numeric: {value!r}"})
                elif not 0 <= pct <= 100:
                    issues.append({"path": child, "kind": "percent_out_of_range",
                                   "detail": f"percent {pct} outside 0-100"})
            _walk(value, child, issues)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            _walk(item, f"{path}[{index}]", issues)


def build_report(data):
    issues = []
    _walk(data, "", issues)
    counts = {}
    for issue in issues:
        counts[issue["kind"]] = counts.get(issue["kind"], 0) + 1
    return {"schema": SCHEMA, "issue_count": len(issues),
            "counts": counts, "issues": issues}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON file of metrics / results / cards")
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"metric_range_sanity: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, (dict, list)):
        print("metric_range_sanity: top level must be an object or list", file=sys.stderr)
        return 2
    report = build_report(data)
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
