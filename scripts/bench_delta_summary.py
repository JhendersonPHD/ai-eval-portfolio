#!/usr/bin/env python3
"""bench_delta_summary.py — benchmark delta TABLE (mm4 wave 254).

Read-only stdlib CLI comparing a BASELINE and a CANDIDATE benchmark JSON
file (any of the ~40 shapes under ``runs/*/result*.json`` — vlm-grounding,
pass-rate-ci-table, moe-kv-slo, cua-error-cascade, safety-pipeline …) into
a **percentage-delta Markdown table** with regression highlights — the
artifact a video chapter or PR comment needs, which no sibling produces:

  * ``diff_eval_results.py`` (et6-w291) prints *absolute* deltas with a
    tolerance-equality status — no percentage, no Markdown table, no report
    file, no noise band;
  * ``check_benchmark_schema`` / ``check_benchmark_seed_repro`` validate one
    file in isolation — they never compare two;
  * ``check_dup_json_keys`` guards key hygiene, not scores.

Semantics (industry-grounded, 2 web lookups on 2026-12-24):
  * every numeric scalar leaf becomes a metric at its dot path
    (``headline.grounding_accuracy``); lists/bools/strings are NOT metrics;
  * ``delta = candidate - baseline``,
    ``pct = delta / abs(baseline) * 100`` — percent-of-baseline is the unit
    CI perf gates speak in (CodSpeed docs: "the percentage of performance
    degradation relative to your default branch that is considered
    acceptable"; Firefox Raptor alert thresholds are percents);
  * a regression is REAL when the bad-direction movement exceeds the
    threshold. Default ``--threshold-pct 5.0`` sits above Raptor's 2 %
    alert band (single-run eval noise) and below the ~7 % benchstat
    significance floor quoted at proofline.sh;
  * direction: the LAST dot-segment contains one of
    loss|err|latency|_ms|ms_|drift|violation|leak|cascade|breach|
    contaminated|defect|worst|failures|false_ → lower is better, else
    higher is better; ``--higher-better`` / ``--lower-better`` exact dot
    paths override the token heuristic.

Laws (rc 2):
  R1 regression      bad-direction pct > --threshold-pct
  R2 unpaired        metric exists in one file only — the silent way a
                     benchmark "improves" is by dropping cases
  R3 invalid value   non-finite numeric; ``json.loads`` accepts NaN /
                     Infinity by default, so it must be rejected explicitly
  R4 zero baseline   baseline == 0 but candidate != 0 → pct undefined; the
                     absolute change carries the signal (0 -> 3 passes is
                     exactly what a gate must catch)

Advisories (never affect rc):
  A1 improvement beyond --improve-pct (default = threshold)
  A2 movement inside ±--noise-pct band, or exact equality
  A3 absolute swing >= --abs-flag even when pct looks small

Exit codes:
  rc 2  >=1 law fired | rc 1  fail-closed (missing/bad JSON, non-object
  top level, zero paired rows, non-positive thresholds) | rc 0  clean.

``--md`` writes ``reports/bench-delta-summary-audit.{md,json}``.
Deterministic: rows sorted by (flag tier, -abs(pct), key); laws and
advisories sorted by (code, key).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

SCHEMA = "l3-portfolio/bench-delta-summary/v1"
DEFAULT_ROOT = Path(__file__).resolve().parent.parent
REPORT_STEM = "bench-delta-summary-audit"

LOWER_BETTER_TOKENS = (
    "loss", "err", "latency", "_ms", "ms_", "drift", "violation", "leak",
    "cascade", "breach", "contaminated", "defect", "false_", "worst",
    "violations", "failures",
)


def _reject_constant(name: str) -> float:  # json parse_constant hook
    raise ValueError(f"invalid JSON constant {name!r}")


def numeric_leaves(obj: Any, prefix: str = "") -> dict[str, float]:
    """Flatten numeric scalars to dot paths; bool/list/dict/str excluded."""
    out: dict[str, float] = {}
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        if isinstance(obj, int):
            out[prefix] = float(obj)
        elif math.isfinite(obj):
            out[prefix] = obj
        else:
            out[prefix] = float("nan")  # sentinel; R3 surfaces it
        return out
    if isinstance(obj, dict):
        for key in sorted(obj):
            if not isinstance(key, str):
                continue
            sub = f"{prefix}.{key}" if prefix else key
            out.update(numeric_leaves(obj[key], sub))
    return out


def direction(key: str, higher: set[str], lower: set[str]) -> str:
    if key in higher:
        return "higher"
    if key in lower:
        return "lower"
    leaf = key.rsplit(".", 1)[-1].lower()
    for tok in LOWER_BETTER_TOKENS:
        if tok in leaf:
            return "lower"
    return "higher"


def fmt(x: float) -> str:
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "+Inf" if x > 0 else "-Inf"
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.4g}"


def compare(base: dict, cand: dict, *, threshold_pct: float,
            noise_pct: float, improve_pct: float, abs_flag: float,
            higher: set[str], lower: set[str]) -> dict:
    b_leaves = numeric_leaves(base)
    c_leaves = numeric_leaves(cand)
    keys = sorted(set(b_leaves) | set(c_leaves))
    rows: list[dict] = []
    laws: list[dict] = []
    advisories: list[dict] = []

    for key in keys:
        in_b, in_c = key in b_leaves, key in c_leaves
        bv, cv = b_leaves.get(key), c_leaves.get(key)
        dirn = direction(key, higher, lower)
        nan_b = in_b and math.isnan(bv)
        nan_c = in_c and math.isnan(cv)
        if nan_b or nan_c:
            laws.append({"law": "R3", "key": key, "detail": "non-finite "
                         f"numeric (NaN/Infinity): baseline={nan_b} "
                         f"candidate={nan_c}"})
            rows.append({"key": key,
                         "baseline": fmt(bv) if in_b else "—",
                         "candidate": fmt(cv) if in_c else "—",
                         "delta": "n/a", "pct": "n/a",
                         "flag": "R3 invalid", "direction": dirn})
            continue
        if in_b != in_c:
            laws.append({"law": "R2", "key": key, "detail":
                         "present in baseline only (candidate dropped it)"
                         if in_b else
                         "present in candidate only (new metric)"})
            rows.append({"key": key,
                         "baseline": fmt(bv) if in_b else "—",
                         "candidate": fmt(cv) if in_c else "—",
                         "delta": "n/a", "pct": "n/a",
                         "flag": "R2 unpaired", "direction": dirn})
            continue
        d = cv - bv
        bad_sign = -1.0 if dirn == "lower" else 1.0
        if bv == 0:
            if cv == 0:
                rows.append({"key": key, "baseline": "0",
                             "candidate": "0", "delta": "0",
                             "pct": "0.0", "flag": "same",
                             "direction": dirn})
                continue
            laws.append({"law": "R4", "key": key, "detail":
                         f"baseline 0 -> candidate {fmt(cv)}: pct "
                         "undefined, absolute change carries the signal"})
            rows.append({"key": key, "baseline": "0",
                         "candidate": fmt(cv), "delta": fmt(d),
                         "pct": "n/a", "flag": "R4 zero-base",
                         "direction": dirn})
            continue
        pct = (d / abs(bv)) * 100.0
        signed = pct                        # pct already carries sign of d
        worse = max(0.0, -pct * bad_sign)   # % moved the BAD way
        flag = "ok"
        if abs(d) <= 1e-12:
            flag = "same"
            advisories.append({"advisory": "A2", "key": key,
                               "detail": "exact equality"})
        elif worse > threshold_pct:
            flag = f"REGRESSION -{worse:.1f}%"
            laws.append({"law": "R1", "key": key, "detail":
                         f"{dirn}-is-better {fmt(bv)} -> {fmt(cv)} "
                         f"({pct:+.1f}%) breaches {threshold_pct:g}%"})
        elif worse > 0:
            flag = f"regressed -{worse:.1f}% (within threshold)"
        elif signed * bad_sign > improve_pct:
            flag = f"improved +{signed * bad_sign:.1f}%"
            advisories.append({"advisory": "A1", "key": key, "detail":
                               f"improvement {signed * bad_sign:.1f}% "
                               f"exceeds {improve_pct:g}%"})
        else:
            flag = "improved" if signed * bad_sign > 0 else "ok"
        if abs(d) > 1e-12 and abs(pct) <= noise_pct:
            advisories.append({"advisory": "A2", "key": key, "detail":
                               f"|{pct:+.1f}%| inside {noise_pct:g}% "
                               "noise band"})
        if abs_flag > 0 and abs(d) >= abs_flag:
            advisories.append({"advisory": "A3", "key": key, "detail":
                               f"absolute swing {fmt(abs(d))} >= "
                               f"{fmt(abs_flag)}"})
        rows.append({"key": key, "baseline": fmt(bv),
                     "candidate": fmt(cv),
                     "delta": f"{d:+.4g}" if d else "0",
                     "pct": f"{pct:+.1f}%", "flag": flag,
                     "direction": dirn})

    laws.sort(key=lambda item: (item["law"], item["key"]))
    advisories.sort(key=lambda item: (item["advisory"], item["key"]))
    counts = {
        "rows": len(rows),
        "metrics_baseline": len(b_leaves),
        "metrics_candidate": len(c_leaves),
        "laws": len(laws),
        "R1": sum(1 for x in laws if x["law"] == "R1"),
        "R2": sum(1 for x in laws if x["law"] == "R2"),
        "R3": sum(1 for x in laws if x["law"] == "R3"),
        "R4": sum(1 for x in laws if x["law"] == "R4"),
        "advisories": len(advisories),
        "A1": sum(1 for x in advisories if x["advisory"] == "A1"),
        "A2": sum(1 for x in advisories if x["advisory"] == "A2"),
        "A3": sum(1 for x in advisories if x["advisory"] == "A3"),
    }
    return {"schema": SCHEMA, "counts": counts, "laws": laws,
            "advisories": advisories, "rows": rows,
            "params": {"threshold_pct": threshold_pct,
                       "noise_pct": noise_pct,
                       "improve_pct": improve_pct,
                       "abs_flag": abs_flag}}


def pct_abs(row: dict) -> float:
    s = row["pct"].rstrip("%").lstrip("+-")
    try:
        return abs(float(s))
    except ValueError:
        return 0.0


def rank(row: dict) -> tuple:
    f = row["flag"]
    tier = (0 if f.startswith("REGRESSION") else
            1 if f.startswith("regressed") else
            2 if f in ("R2 unpaired", "R3 invalid", "R4 zero-base") else 3)
    return (tier, -pct_abs(row), row["key"])


def to_md(rep: dict, base_name: str, cand_name: str) -> str:
    c = rep["counts"]
    p = rep["params"]
    lines = [
        f"# Benchmark delta summary — `{base_name}` → `{cand_name}`",
        "",
        f"- schema: `{rep['schema']}`",
        f"- metrics: baseline={c['metrics_baseline']} "
        f"candidate={c['metrics_candidate']} rows={c['rows']}",
        f"- thresholds: regression >{p['threshold_pct']:g}% | noise "
        f"±{p['noise_pct']:g}% | improvement >{p['improve_pct']:g}%",
        f"- **laws={c['laws']}** (R1 regression {c['R1']}, "
        f"R2 unpaired {c['R2']}, R3 invalid {c['R3']}, "
        f"R4 zero-base {c['R4']}) | advisories={c['advisories']} "
        f"(A1 {c['A1']}, A2 {c['A2']}, A3 {c['A3']})",
        "",
        "| metric | baseline | candidate | delta | delta% | dir | flag |",
        "|---|---:|---:|---:|---:|---|---|",
    ]
    for row in sorted(rep["rows"], key=rank):
        lines.append(f"| `{row['key']}` | {row['baseline']} | "
                     f"{row['candidate']} | {row['delta']} | "
                     f"{row['pct']} | {row['direction']} | {row['flag']} |")
    if rep["laws"]:
        lines += ["", "## Laws (blocking)", ""]
        for item in rep["laws"]:
            lines.append(f"- **{item['law']}** `{item['key']}` — "
                         f"{item['detail']}")
    if rep["advisories"]:
        lines += ["", "## Advisories (informational)", ""]
        for item in rep["advisories"]:
            lines.append(f"- {item['advisory']} `{item['key']}` — "
                         f"{item['detail']}")
    return "\n".join(lines) + "\n"


def load(path: Path) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"),
                     parse_constant=_reject_constant)
    if not isinstance(doc, dict):
        raise ValueError(f"{path}: top level must be a JSON object")
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="bench_delta_summary.py",
        description="baseline-vs-candidate benchmark delta table")
    ap.add_argument("baseline", type=Path, help="BASELINE benchmark JSON")
    ap.add_argument("candidate", type=Path, help="CANDIDATE benchmark JSON")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT,
                    help="repo root for --md reports")
    ap.add_argument("--threshold-pct", type=float, default=5.0)
    ap.add_argument("--noise-pct", type=float, default=1.0)
    ap.add_argument("--improve-pct", type=float, default=None)
    ap.add_argument("--abs-flag", type=float, default=0.0)
    ap.add_argument("--higher-better", action="append", default=[],
                    metavar="PATH")
    ap.add_argument("--lower-better", action="append", default=[],
                    metavar="PATH")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload")
    ap.add_argument("--md", action="store_true",
                    help=f"write reports/{REPORT_STEM}.{{md,json}}")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    improve = (args.improve_pct if args.improve_pct is not None
               else args.threshold_pct)
    if args.threshold_pct <= 0 or improve <= 0 or args.noise_pct < 0:
        print("threshold-pct/improve-pct must be positive; "
              "noise-pct must be >= 0", file=sys.stderr)
        return 1
    for label, path in (("baseline", args.baseline),
                        ("candidate", args.candidate)):
        if not path.is_file():
            print(f"{label}: not a file: {path}", file=sys.stderr)
            return 1
    try:
        base, cand = load(args.baseline), load(args.candidate)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"load failed: {exc}", file=sys.stderr)
        return 1

    rep = compare(base, cand, threshold_pct=args.threshold_pct,
                  noise_pct=args.noise_pct, improve_pct=improve,
                  abs_flag=args.abs_flag,
                  higher=set(args.higher_better),
                  lower=set(args.lower_better))
    c = rep["counts"]
    if c["rows"] == 0:
        print("no paired numeric metrics between the two files "
              "(schema drift?)", file=sys.stderr)
        return 1
    rc = 2 if c["laws"] else 0
    md = to_md(rep, args.baseline.name, args.candidate.name)
    if args.quiet:
        print(f"bench_delta_summary: {c['rows']} metrics, "
              f"{c['laws']} laws, {c['advisories']} advisories -> rc {rc}")
    else:
        sys.stdout.write(md)
    if args.json:
        print(json.dumps(rep, indent=1, sort_keys=True,
                         ensure_ascii=True))
    if args.md:
        outdir = args.root / "reports"
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / f"{REPORT_STEM}.md").write_text(md, encoding="utf-8")
        (outdir / f"{REPORT_STEM}.json").write_text(
            json.dumps(rep, indent=1, sort_keys=True,
                       ensure_ascii=True) + "\n", encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
