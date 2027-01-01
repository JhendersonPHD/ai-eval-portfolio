#!/usr/bin/env python3
"""Metric direction lint: every registry metric declares higher_is_better.

Pure Python, stdlib only. Reads a benchmark metric registry as JSON
(a list of metric objects, a document with a ``metrics`` array, or a
name -> spec mapping) or JSONL (one metric object per line). Each metric
needs a name and an explicit boolean ``higher_is_better``; a redundant
``direction`` field ("higher"/"lower") must agree with it. Duplicate
names and non-boolean directions are errors; a missing ``unit`` is a
warning. Exit 0 clean, 1 errors, 2 bad input. Schema
``l3-portfolio/metric-dir-lint/v1``.
"""
import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/metric-dir-lint/v1"
NAME_KEYS = ("name", "key", "id", "metric")


def _metric_name(spec, fallback=None):
    for key in NAME_KEYS:
        value = spec.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return fallback


def _extract_metrics(document):
    if isinstance(document, list):
        return document
    if isinstance(document, dict):
        if isinstance(document.get("metrics"), list):
            return document["metrics"]
        if all(isinstance(v, dict) for v in document.values()):
            return [{**v, "name": k} for k, v in document.items()]
    raise ValueError("registry must be a list, a {'metrics': [...]} document, or a name->spec mapping")

def load_metrics(path):
    text = Path(path).read_text(encoding="utf-8")

    try:
        document = json.loads(text)
    except json.JSONDecodeError:
        document = None
    if isinstance(document, (list, dict)) and (
            isinstance(document, list) or isinstance(document.get("metrics"), list)
            or all(isinstance(v, dict) for v in document.values())):
        return _extract_metrics(document)
    metrics = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON: {exc}") from exc
        if not isinstance(record, dict):
            raise ValueError(f"line {line_no}: metric must be an object")
        metrics.append(record)
    if not metrics:
        raise ValueError("no metrics found")
    return metrics


def lint_metrics(metrics):
    errors, warnings, summary, seen = [], [], [], set()
    for index, spec in enumerate(metrics):
        if not isinstance(spec, dict):
            errors.append({"index": index, "kind": "not_object", "detail": "metric must be an object"})
            continue
        name = _metric_name(spec)
        if not name:
            errors.append({"index": index, "kind": "missing_name", "detail": "no name/key/id"})
            continue
        if name in seen:
            errors.append({"name": name, "kind": "duplicate_name", "detail": "metric declared twice"})
        seen.add(name)
        higher = spec.get("higher_is_better", None)
        if "higher_is_better" not in spec:
            errors.append({"name": name, "kind": "missing_higher_is_better",
                           "detail": "declare higher_is_better explicitly (true or false)"})
        elif not isinstance(higher, bool):
            errors.append({"name": name, "kind": "non_boolean_higher_is_better",
                           "detail": f"higher_is_better must be true/false, got {higher!r}"})
        elif "direction" in spec:
            expected = "higher" if higher else "lower"
            if str(spec["direction"]).lower() != expected:
                errors.append({"name": name, "kind": "direction_mismatch",
                               "detail": f"direction {spec['direction']!r} disagrees with higher_is_better={higher}"})
        if "unit" not in spec:
            warnings.append({"name": name, "kind": "missing_unit", "detail": "no unit declared"})
        summary.append({"name": name, "higher_is_better": higher if isinstance(higher, bool) else None})
    return {"schema": SCHEMA, "n_metrics": len(metrics), "errors": errors,
            "warnings": warnings, "metrics": summary, "ok": not errors}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="metric registry JSON or JSONL")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    try:
        report = lint_metrics(load_metrics(args.input))
    except (OSError, ValueError) as exc:
        print(f"metric_dir_lint: {exc}", file=sys.stderr)
        return 2
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
