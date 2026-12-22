#!/usr/bin/env python3
"""benchmark_matrix_md.py — structured run JSON -> clean Markdown benchmark summary table.

Schema l3-portfolio/benchmark-matrix/v1. Pure stdlib (json/argparse/hashlib/os/sys),
zero deps, offline, byte-deterministic. Reads a payload:

    {"schema": "l3-portfolio/benchmark-matrix/v1",
     "runs": [{"name": str, "metric": str, "value": number,
               "unit": str?, "baseline": number?, "status": "pass|warn|fail"?,
               "notes": str?}, ...]}

and renders a GFM table sorted by (metric, name) — deterministic under any input
order. Cell escaping is backslash-first (W236 law): "\\" -> "\\\\", "|" -> "\\|" so
pipes inside notes survive the round trip unambiguously. Deltas are signed %g when a
numeric baseline exists, else an em-dash placeholder.

Laws:
  L1 escape   — backslash-first pipe escaping in every text cell.
  L2 sort     — rows sorted by (metric, name); shuffled input -> identical bytes.
  L3 validate — per-run reason codes: missing_name, missing_metric,
                nonnumeric_value, bad_status, bad_schema (schema key present and wrong).
                Invalid runs are dropped from the table and reported in findings.
  L4 delta    — signed %g delta iff value AND baseline are numeric; else em-dash.
  L5 header   — frozen header + alignment row (value/baseline/delta right-aligned).
  L6 empty    — zero valid runs -> header + "(no runs)" italic note, rc 0.
  L7 rc       — 0 ok, 1 findings, 2 read/parse error. --json payload carries
                rows/findings/markdown_sha256. --out writes atomically (tmp+replace).

Usage:
  benchmark_matrix_md.py runs.json [--out out.md] [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

SCHEMA = "l3-portfolio/benchmark-matrix/v1"
HEADER = "| Benchmark | Metric | Value | Unit | Baseline | Delta | Status | Notes |"
ALIGN = "|---|---|---:|---:|---:|---:|---|---|"
EMDASH = "\u2014"
STATUSES = ("pass", "warn", "fail")


def escape_cell(s: str) -> str:
    """L1: backslash-first pipe escaping (W236 law)."""
    return s.replace("\\", "\\\\").replace("|", "\\|")


def fmt_num(v: object) -> str:
    return f"{v:g}" if isinstance(v, (int, float)) and not isinstance(v, bool) else EMDASH


def validate_run(run: object, index: int) -> tuple[dict | None, list[dict]]:
    """L3: return (normalized row or None, findings for this run)."""
    codes: list[dict] = []
    if not isinstance(run, dict):
        return None, [{"index": index, "name": None, "code": "missing_name",
                       "detail": "run is not an object"}]
    name = run.get("name")
    metric = run.get("metric")
    value = run.get("value")
    if not isinstance(name, str) or not name.strip():
        codes.append({"index": index, "name": name if isinstance(name, str) else None,
                      "code": "missing_name", "detail": "name absent/blank/non-string"})
    if not isinstance(metric, str) or not metric.strip():
        codes.append({"index": index, "name": name, "code": "missing_metric",
                      "detail": "metric absent/blank/non-string"})
    numeric_value = isinstance(value, (int, float)) and not isinstance(value, bool)
    if not numeric_value:
        codes.append({"index": index, "name": name, "code": "nonnumeric_value",
                      "detail": f"value is {type(value).__name__}"})
    status = run.get("status")
    if status is not None and status not in STATUSES:
        codes.append({"index": index, "name": name, "code": "bad_status",
                      "detail": f"status {status!r} not in {STATUSES}"})
    if codes:
        return None, codes
    baseline = run.get("baseline")
    numeric_baseline = isinstance(baseline, (int, float)) and not isinstance(baseline, bool)
    return {
        "name": name.strip(),
        "metric": metric.strip(),
        "value": value,
        "unit": run.get("unit") if isinstance(run.get("unit"), str) else "",
        "baseline": baseline if numeric_baseline else None,
        "status": status if status else EMDASH,
        "notes": run.get("notes") if isinstance(run.get("notes"), str) else "",
    }, []


def delta_cell(row: dict) -> str:
    """L4: signed %g delta iff value AND baseline numeric."""
    if row["baseline"] is None:
        return EMDASH
    d = row["value"] - row["baseline"]
    return f"{d:+g}" if d else "0"


def render(payload: object) -> tuple[str, list[dict], int]:
    """Return (markdown, findings, row_count). Pure + deterministic."""
    findings: list[dict] = []
    if not isinstance(payload, dict):
        return "", [{"index": -1, "name": None, "code": "bad_schema",
                     "detail": "payload is not an object"}], 0
    schema = payload.get("schema")
    if schema is not None and schema != SCHEMA:
        findings.append({"index": -1, "name": None, "code": "bad_schema",
                         "detail": f"schema {schema!r} != {SCHEMA!r}"})
    runs = payload.get("runs")
    if not isinstance(runs, list):
        runs = []
        findings.append({"index": -1, "name": None, "code": "missing_runs",
                         "detail": "runs absent or not a list"})
    rows: list[dict] = []
    for i, run in enumerate(runs):
        row, codes = validate_run(run, i)
        findings.extend(codes)
        if row is not None:
            rows.append(row)
    rows.sort(key=lambda r: (r["metric"], r["name"]))  # L2
    lines = [HEADER, ALIGN]  # L5
    for r in rows:
        lines.append("| " + " | ".join([
            escape_cell(r["name"]),
            escape_cell(r["metric"]),
            fmt_num(r["value"]),
            escape_cell(r["unit"]),
            fmt_num(r["baseline"]) if r["baseline"] is not None else EMDASH,
            delta_cell(r),
            escape_cell(r["status"]),
            escape_cell(r["notes"]),
        ]) + " |")
    if not rows:  # L6
        lines.append("*(no runs)*")
    return "\n".join(lines) + "\n", findings, len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="JSON -> Markdown benchmark summary table")
    ap.add_argument("input", help="runs JSON payload")
    ap.add_argument("--out", help="write markdown here (atomic tmp+replace)")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="emit payload JSON {rows, findings, markdown_sha256} instead of markdown")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"benchmark_matrix_md: read/parse error: {exc}", file=sys.stderr)
        return 2
    md, findings, n = render(payload)
    sha = hashlib.sha256(md.encode("utf-8")).hexdigest()
    if args.as_json:
        print(json.dumps({"schema": SCHEMA, "ok": not findings, "rows": n,
                          "findings": findings, "markdown_sha256": sha},
                         ensure_ascii=False, sort_keys=True))
    else:
        sys.stdout.write(md)
    if args.out:
        tmp = args.out + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(md)
        os.replace(tmp, args.out)
    return 1 if findings else 0  # L7


if __name__ == "__main__":
    raise SystemExit(main())