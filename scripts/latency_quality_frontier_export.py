#!/usr/bin/env python3
"""Latency-vs-quality Pareto frontier export from a JSON config array.

Input: a JSON array, one object per model configuration:
    {"model": "name", "latency_ms": >= 0, "quality": 0-1 or 0-100}
Quality > 1 is normalized by /100. A config is dominated when another
has latency <= and quality >= with at least one strict; identical
(latency, quality) configs do not dominate each other. Frontier is
sorted by latency ascending. Exports md (default) | csv | json.
Stdlib only, offline, clockless. rc 0 ok / 2 input law.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

DEMO = [
    {"model": "fast-weak", "latency_ms": 40, "quality": 0.55},
    {"model": "mid", "latency_ms": 200, "quality": 0.82},
    {"model": "mid-slow", "latency_ms": 350, "quality": 0.82},
    {"model": "strong", "latency_ms": 800, "quality": 0.95},
    {"model": "strong-slower", "latency_ms": 1200, "quality": 0.90},
]


def normalize(rows: list[dict]) -> list[dict]:
    out = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict) or not str(r.get("model", "")).strip():
            raise ValueError(f"row {i}: model required")
        lat, q = r.get("latency_ms"), r.get("quality")
        if isinstance(lat, bool) or not isinstance(lat, (int, float)) or not math.isfinite(lat) or lat < 0:
            raise ValueError(f"row {i}: latency_ms must be a finite number >= 0, got {lat!r}")
        if isinstance(q, bool) or not isinstance(q, (int, float)) or not math.isfinite(q) or q < 0 or q > 100:
            raise ValueError(f"row {i}: quality must be a number in 0-100, got {q!r}")
        out.append({"model": str(r["model"]).strip(), "latency_ms": float(lat),
                    "quality": q / 100.0 if q > 1 else float(q)})
    if not out:
        raise ValueError("no configs")
    return out


def frontier(rows: list[dict]) -> dict:
    def dominates(a, b):
        return a["latency_ms"] <= b["latency_ms"] and a["quality"] >= b["quality"] and (
            a["latency_ms"] < b["latency_ms"] or a["quality"] > b["quality"])
    front, dominated = [], []
    for r in rows:
        doms = sorted({o["model"] for o in rows if o is not r and dominates(o, r)})
        (dominated if doms else front).append({**r, "dominated_by": doms})
    front.sort(key=lambda r: (r["latency_ms"], -r["quality"], r["model"]))
    dominated.sort(key=lambda r: (r["latency_ms"], -r["quality"], r["model"]))
    return {"frontier": front, "dominated": dominated}


def render_md(f: dict) -> str:
    lines = ["# Latency-vs-Quality Pareto Frontier", "",
             "| model | latency_ms | quality | status | dominated_by |",
             "|---|---|---|---|---|"]
    for r in [*f["frontier"], *f["dominated"]]:
        lines.append(f"| `{r['model']}` | {r['latency_ms']:g} | {r['quality']:.4f} | "
                     f"{'frontier' if r in f['frontier'] else 'dominated'} | {', '.join(r['dominated_by']) or '-'} |")
    return "\n".join(lines) + "\n"


def render_csv(f: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["model", "latency_ms", "quality", "status", "dominated_by"])
    for r in [*f["frontier"], *f["dominated"]]:
        w.writerow([r["model"], f"{r['latency_ms']:g}", f"{r['quality']:.4f}",
                    "frontier" if r in f["frontier"] else "dominated", ";".join(r["dominated_by"])])
    return out.getvalue()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", nargs="?", type=Path)
    ap.add_argument("--format", choices=("md", "csv", "json"), default="md")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args(argv)
    try:
        rows = DEMO if args.demo else json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("input must be a JSON array")
        f = frontier(normalize(rows))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"latency_quality_frontier_export: {exc}", file=sys.stderr)
        return 2
    if args.format == "md":
        print(render_md(f), end="")
    elif args.format == "csv":
        print(render_csv(f), end="")
    else:
        print(json.dumps(f, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
