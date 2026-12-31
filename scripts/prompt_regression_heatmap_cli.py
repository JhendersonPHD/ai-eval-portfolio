#!/usr/bin/env python3
"""Prompt regression heatmap: failure clusters x prompt ids.

Reads eval records (CSV or JSONL) with fields ``prompt_id``, ``cluster``
and ``passed`` (true/false, 1/0, yes/no). Builds a cluster x prompt_id
matrix of failure rates: cell = ``failures/total`` with the rate, e.g.
``2/3 (0.67)``; empty cells render ``-`` (never zero-filled). Rows and
columns are sorted for byte-deterministic output. Stdlib only, offline.

rc 0 ok / 2 input law (missing file, missing column, bad passed, no rows).
Formats: --format md (default) | csv | json. --demo prints a fixture.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

TRUE = {"true", "1", "yes", "pass", "passed"}
FALSE = {"false", "0", "no", "fail", "failed"}


def parse_passed(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        if v in (0, 1):
            return bool(v)
        raise ValueError(f"passed must be 0/1, got {v!r}")
    s = str(v).strip().casefold()
    if s in TRUE:
        return True
    if s in FALSE:
        return False
    raise ValueError(f"passed must be true/false/1/0, got {v!r}")


def load_records(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".jsonl":
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        raise ValueError("no records")
    for i, r in enumerate(rows):
        for f in ("prompt_id", "cluster", "passed"):
            if f not in r or r[f] is None or str(r[f]).strip() == "":
                raise ValueError(f"row {i}: {f} missing/empty")
        parse_passed(r["passed"])  # validate eagerly
    return rows


def build_heatmap(records: list[dict]) -> dict:
    total: Counter = Counter()
    fails: Counter = Counter()
    for r in records:
        key = (str(r["cluster"]).strip(), str(r["prompt_id"]).strip())
        total[key] += 1
        if not parse_passed(r["passed"]):
            fails[key] += 1
    clusters = sorted({k[0] for k in total})
    prompts = sorted({k[1] for k in total})
    cells = {}
    for c in clusters:
        for p in prompts:
            n = total.get((c, p), 0)
            cells[f"{c}\x00{p}"] = {"failures": fails.get((c, p), 0), "total": n,
                                    "rate": round(fails.get((c, p), 0) / n, 4) if n else None}
    return {"clusters": clusters, "prompts": prompts, "cells": cells,
            "total_records": len(records)}


def render_md(h: dict) -> str:
    lines = ["# Prompt Regression Heatmap", "",
             f"Records: {h['total_records']}. Cell = `failures/total (rate)`; `-` = no records.",
             "", "| cluster \\ prompt_id | " + " | ".join(h["prompts"]) + " |",
             "|---|" + "---|" * len(h["prompts"])]
    for c in h["clusters"]:
        row = [f"| `{c}`"]
        for p in h["prompts"]:
            cell = h["cells"][f"{c}\x00{p}"]
            row.append(f"| {cell['failures']}/{cell['total']} ({cell['rate']:.2f})" if cell["total"] else "| -")
        lines.append(" ".join(row) + " |")
    return "\n".join(lines) + "\n"


def render_csv(h: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["cluster", *h["prompts"]])
    for c in h["clusters"]:
        w.writerow([c, *[
            f"{h['cells'][f'{c}\x00{p}']['failures']}/{h['cells'][f'{c}\x00{p}']['total']}"
            if h["cells"][f"{c}\x00{p}"]["total"] else ""
            for p in h["prompts"]]])
    return out.getvalue()


DEMO = [
    {"prompt_id": "p-v1", "cluster": "format", "passed": True},
    {"prompt_id": "p-v1", "cluster": "format", "passed": False},
    {"prompt_id": "p-v2", "cluster": "format", "passed": False},
    {"prompt_id": "p-v2", "cluster": "format", "passed": False},
    {"prompt_id": "p-v2", "cluster": "reasoning", "passed": True},
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", nargs="?", type=Path)
    ap.add_argument("--format", choices=("md", "csv", "json"), default="md")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args(argv)
    try:
        records = DEMO if args.demo else load_records(args.input)
        h = build_heatmap(records)
    except (OSError, ValueError, json.JSONDecodeError, csv.Error) as exc:
        print(f"prompt_regression_heatmap: {exc}", file=sys.stderr)
        return 2
    if args.format == "md":
        print(render_md(h), end="")
    elif args.format == "csv":
        print(render_csv(h), end="")
    else:
        print(json.dumps({"clusters": h["clusters"], "prompts": h["prompts"],
                          "total_records": h["total_records"],
                          "cells": {k.replace("\x00", "|"): v for k, v in h["cells"].items()}}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
