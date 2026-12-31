#!/usr/bin/env python3
"""Diff summary between two eval report JSON files (stdlib only).

Report schema (both files must be JSON objects):

    {"metrics": {"accuracy": 0.84, "latency_ms": {"value": 120, "direction": "lower"}},
     "slices": {"neutral": {"accuracy": 0.9}, "adversarial": {"accuracy": 0.7}}}

Metric values are numbers or ``{"value": number, "direction": "higher"|"lower"}``
(higher-better by default; ``--direction NAME:higher|lower`` overrides).
Each metric and slice-metric is classified gain / regression / unchanged
(within ``--tolerance``), added, or removed. Direction only matters for
changed values: a rise in a higher-better metric is a gain.

Usage:
    python3 tools/eval_run_diff.py OLD.json NEW.json [--json]
        [--tolerance 0.0] [--direction NAME:higher|lower ...]
Exit 0 no regressions, 1 >=1 regression, 2 bad input.
"""
import argparse
import json
import sys
from pathlib import Path

_DIRECTIONS = ("higher", "lower")


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse_metric(entry, where):
    if _is_number(entry):
        return float(entry), "higher"
    if isinstance(entry, dict) and _is_number(entry.get("value")) \
            and entry.get("direction", "higher") in _DIRECTIONS:
        return float(entry["value"]), entry.get("direction", "higher")
    raise ValueError(f"{where}: metric must be a number or {{value, direction}}")


def load_report(path):
    """Return (metrics, slices) as {name: (value, direction)} / {slice: {name: (value, direction)}}."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise ValueError(f"{path}: report must be a JSON object")
    metrics = {}
    for name, entry in doc.get("metrics", {}).items():
        metrics[name] = _parse_metric(entry, f"{path} metrics.{name}")
    slices = {}
    for slice_name, body in doc.get("slices", {}).items():
        if not isinstance(body, dict):
            raise ValueError(f"{path} slices.{slice_name}: must be an object")
        slices[slice_name] = {name: _parse_metric(entry, f"{path} slices.{slice_name}.{name}")
                              for name, entry in body.items()}
    return metrics, slices


def _classify(old, new, direction, tolerance):
    if abs(new - old) <= tolerance:
        return "unchanged"
    improved = new > old if direction == "higher" else new < old
    return "gain" if improved else "regression"


def _diff_section(old, new, tolerance, directions):
    rows = []
    for name in sorted(set(old) | set(new)):
        if name not in old:
            rows.append({"metric": name, "status": "added", "old": None, "new": new[name][0],
                         "delta": None, "direction": directions.get(name, new[name][1])})
        elif name not in new:
            rows.append({"metric": name, "status": "removed", "old": old[name][0], "new": None,
                         "delta": None, "direction": directions.get(name, old[name][1])})
        else:
            ov, nv = old[name][0], new[name][0]
            direction = directions.get(name, new[name][1])
            rows.append({"metric": name, "status": _classify(ov, nv, direction, tolerance),
                         "old": ov, "new": nv, "delta": nv - ov, "direction": direction})
    return rows


def diff_reports(old_metrics, old_slices, new_metrics, new_slices,
                 tolerance=0.0, directions=None):
    """Return a structured diff: top-level metrics + per-slice metric rows."""
    directions = directions or {}
    metrics = _diff_section(old_metrics, new_metrics, tolerance, directions)
    slices = {}
    for name in sorted(set(old_slices) | set(new_slices)):
        slices[name] = _diff_section(old_slices.get(name, {}), new_slices.get(name, {}),
                                     tolerance, directions)
    counts = {}
    for row in metrics + [r for rows in slices.values() for r in rows]:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {"metrics": metrics, "slices": slices, "counts": counts,
            "regressions": counts.get("regression", 0)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("old", help="baseline eval report JSON")
    ap.add_argument("new", help="candidate eval report JSON")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tolerance", type=float, default=0.0)
    ap.add_argument("--direction", action="append", default=[], metavar="NAME:higher|lower")
    args = ap.parse_args(argv)
    directions = {}
    for spec in args.direction:
        name, _, value = spec.partition(":")
        if not name or value not in _DIRECTIONS:
            print(f"eval_run_diff: bad --direction {spec!r} (want NAME:higher|lower)", file=sys.stderr)
            return 2
        directions[name] = value
    try:
        old_m, old_s = load_report(args.old)
        new_m, new_s = load_report(args.new)
    except ValueError as exc:
        print(f"eval_run_diff: {exc}", file=sys.stderr)
        return 2
    report = diff_reports(old_m, old_s, new_m, new_s, args.tolerance, directions)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        def show(rows, prefix=""):
            for r in rows:
                if r["status"] in ("added", "removed"):
                    print(f"{prefix}{r['metric']}: {r['status']} ({r.get('new', r.get('old'))})")
                elif r["status"] == "unchanged":
                    print(f"{prefix}{r['metric']}: unchanged ({r['old']})")
                else:
                    print(f"{prefix}{r['metric']}: {r['status']} {r['old']} -> {r['new']} "
                          f"(delta {r['delta']:+g}, {r['direction']}-better)")
        show(report["metrics"])
        for name, rows in report["slices"].items():
            print(f"[{name}]")
            show(rows, prefix="  ")
        print(f"counts: {report['counts']}")
    return 1 if report["regressions"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
