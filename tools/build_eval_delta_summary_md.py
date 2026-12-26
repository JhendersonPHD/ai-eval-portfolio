#!/usr/bin/env python3
"""build_eval_delta_summary_md.py — baseline vs candidate benchmark JSON
into reproducible Markdown delta TABLES (wave 343, mm4_ci_portfolio).

WHY THIS EXISTS / DEDUPLICATION
-------------------------------
PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md needs on-screen, citable numbers
for the 30s case-study explainers and the changelog blocks: "accuracy
+4.2 %, latency -12 %" — a delta table generated from the shipped run
artifacts, never retyped. Siblings graded first:

  * ``scripts/bench_delta_summary.py`` (W254) compares two run JSONs too, but
    is an rc GATE over the whole ``runs/`` tree with absolute-delta math and
    its own report stem; its Markdown is a single flag-ordered table with no
    structural-drift section, no pct-escaping law for pipe chars in dot
    paths, and no JSON sidecar of the rendered rows.
  * ``scripts/diff_eval_results.py`` (et6-w291) prints absolute deltas with a
    tolerance-equality status — no percentage, no Markdown, no file output.
  * ``scripts/case_study_metric_table_cli.py`` (W261) is the N-way side-by-side
    renderer (values only, no deltas); ``tools/oss_benchmark_diff_table.py``
    renders HTML for OSS snapshots, not Markdown.

This CLI is the REPORTER: one baseline file + one candidate file in, a
self-contained GFM Markdown delta summary out (verdict block, per-metric
delta table with signed percent, structural drift table, findings list) plus
a JSON sidecar carrying exactly the rows rendered. Determinism law: no
clock, no absolute paths when the inputs live inside the repo, stable sort
(tier, -abs(pct), key) — two runs over the same inputs are byte-identical,
which is what makes the generated block safe to paste into a case study.

METRIC SEMANTICS (industry-grounded; W254's 2026-12-24 lookups +
kenn-io/benchdb regression-analysis and the NVIDIA regression-metrics
overview, checked 2026-12-26 via search_hub):
  * every finite numeric scalar leaf is a metric at its dot path
    (``per_question.q1.exact_match_3runs_rate``); bools, strings, lists and
    dict containers are NOT metrics; ``Infinity``/``NaN`` tokens and
    overflow floats (``1e999``) are rejected as G3, never rendered;
  * ``delta = candidate - baseline``;
    ``pct = delta / abs(baseline) * 100`` — percent-of-baseline is the unit
    CI performance gates speak in (CodSpeed, Firefox Raptor);
  * direction: the LAST dot segment containing one of
    loss|err|latency|_ms|ms_|drift|violation|leak|cascade|breach|
    contaminated|defect|worst|failures|failed|false_ → LOWER is better,
    else higher; exact dot-path overrides win, a key on BOTH override lists
    resolves to higher (diff_eval_results' pinned precedence);
  * a regression is REAL when the bad-direction movement exceeds
    ``--threshold-pct`` (default 5.0, above Raptor's 2 % single-run noise
    alert, below the ~7 % benchstat significance floor).

LAWS (error severity; each affects rc):
  G1 regression        bad-direction |pct| > --threshold-pct
  G2 unpaired          metric present in exactly one file — the silent way a
                       benchmark "improves" is by dropping cases
  G3 invalid value     non-finite numeric leaf (json.loads accepts 1e999
                       as inf; it must not reach a table cell)
  G4 zero baseline     baseline == 0 but candidate != 0 → pct undefined;
                       the absolute change carries the signal

ADVISORIES (rc-neutral unless --strict):
  A1 improvement       good-direction |pct| > --improve-pct (default = threshold)
  A2 inside noise      |pct| <= --noise-pct (default 0.5) or exact equality
  A3 absolute swing    |delta| >= --abs-flag (when given) although pct is
                       small — catches 10000 -> 9400 on a huge denominator

EXIT CODES
----------
  0 clean (no G* findings)   1 findings (or advisories under --strict)
  2 usage/IO (missing file, bad JSON, non-object top level, zero shared
    numeric leaves, non-positive thresholds)
  3 banned tree (any input under ZWork/Probate)

OUTPUT: Markdown to stdout, or with --md to
``reports/eval-delta-summary-audit.md`` + ``.json`` sidecar (schema
``l3-portfolio/eval-delta-summary-md/v1``). Stdlib only, read-only over
inputs, offline, zero CDN.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

SCHEMA = "l3-portfolio/eval-delta-summary-md/v1"
REPO = Path(__file__).resolve().parent.parent
BANNED_ROOTS = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))
REPORT_STEM = "eval-delta-summary-audit"

LOWER_BETTER_TOKENS = (
    "loss", "err", "latency", "_ms", "ms_", "drift", "violation", "leak",
    "cascade", "breach", "contaminated", "defect", "false_", "worst",
    "violations", "failures", "failed",
)

TIERS = {"regression": 0, "zero-base": 1, "improved": 2, "moved": 3,
         "noise": 4, "equal": 5}


def _reject_constant(name: str) -> float:  # json parse_constant hook
    raise ValueError(f"invalid JSON constant {name!r}")


class InputError(Exception):
    """Usage/IO failure; main turns it into rc 2."""


def load_object(path: Path) -> dict[str, Any]:
    """Parse a JSON object file; every failure is a usage error (rc 2)."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"),
                         parse_constant=_reject_constant)
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc.strerror}")
    except (ValueError, UnicodeDecodeError) as exc:
        raise InputError(f"{path} is not valid JSON: {exc}")
    if not isinstance(doc, dict):
        raise InputError(f"{path} top level is {type(doc).__name__}, "
                         "expected object")
    return doc


def numeric_leaves(obj: Any, prefix: str = "") -> dict[str, float]:
    """Flatten finite numeric scalars to dot paths; bool/list/dict/str out.

    Non-finite floats (1e999 -> inf) are collected under the same key with a
    NaN sentinel so G3 can name them without rendering a cell.
    """
    out: dict[str, float] = {}
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        val = float(obj)
        out[prefix] = val if math.isfinite(val) else float("nan")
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
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.4g}"


def fmt_pct(p: float) -> str:
    return f"{p:+.2f}%"


def esc(cell: str) -> str:
    """GFM table-cell escape: pipes would split columns, newlines vanish."""
    return cell.replace("|", "\\|").replace("\n", " ")


def rel_display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO))
    except ValueError:
        return str(path)


def compare(base: dict[str, float], cand: dict[str, float],
            opts: dict[str, Any]) -> dict[str, Any]:
    """Build rows, structural lists, findings and advisories (pure)."""
    rows: list[dict[str, Any]] = []
    findings: list[dict[str, str]] = []
    advisories: list[dict[str, str]] = []
    invalid = [k for k in sorted(base) if math.isnan(base[k])]
    invalid += [k for k in sorted(cand) if math.isnan(cand[k])]
    for key in invalid:
        findings.append({"code": "G3", "kind": "invalid_value", "key": key,
                         "detail": "non-finite numeric leaf cannot be "
                                   "rendered or compared"})
    shared = sorted(set(base) & set(cand) - set(invalid))
    added = sorted(set(cand) - set(base) - set(invalid))
    removed = sorted(set(base) - set(cand) - set(invalid))
    for key in added:
        findings.append({"code": "G2", "kind": "unpaired", "key": key,
                         "detail": f"present only in candidate "
                                   f"({fmt(cand[key])})"})
    for key in removed:
        findings.append({"code": "G2", "kind": "unpaired", "key": key,
                         "detail": f"present only in baseline "
                                   f"({fmt(base[key])})"})
    for key in shared:
        b, c = base[key], cand[key]
        delta = c - b
        dirn = direction(key, opts["higher"], opts["lower"])
        row: dict[str, Any] = {"key": key, "baseline": b, "candidate": c,
                               "delta": delta, "direction": dirn}
        if b == 0.0:
            row["pct"] = None
            if c == 0.0:
                row["status"] = "EQUAL"
                advisories.append({"code": "A2", "kind": "inside_noise",
                                   "key": key,
                                   "detail": "both files report 0"})
            else:
                row["status"] = "ZERO-BASE"
                findings.append({"code": "G4", "kind": "zero_baseline",
                                 "key": key,
                                 "detail": f"baseline 0 -> candidate "
                                           f"{fmt(c)}; absolute delta "
                                           f"{fmt(delta)} carries the "
                                           "signal"})
        else:
            pct = delta / abs(b) * 100.0
            row["pct"] = pct
            bad = (pct < 0 if dirn == "higher" else pct > 0)
            good = not bad and pct != 0
            if bad and abs(pct) > opts["threshold"]:
                row["status"] = "REGRESSION"
                findings.append({"code": "G1", "kind": "regression",
                                 "key": key,
                                 "detail": f"{dirn}-is-better moved "
                                           f"{fmt_pct(pct)} past "
                                           f"±{opts['threshold']:g}%"})
            elif good and abs(pct) > opts["improve"]:
                row["status"] = "IMPROVED"
                advisories.append({"code": "A1", "kind": "improvement",
                                   "key": key,
                                   "detail": f"moved {fmt_pct(pct)} in the "
                                             "better direction"})
            elif delta == 0.0 or abs(pct) <= opts["noise"]:
                row["status"] = "EQUAL" if delta == 0.0 else "NOISE"
                advisories.append({"code": "A2", "kind": "inside_noise",
                                   "key": key,
                                   "detail": "exact equality" if delta == 0.0
                                   else f"|pct| {abs(pct):.2f}% <= "
                                        f"{opts['noise']:g}% noise band"})
            else:
                row["status"] = "MOVED"
            if (opts["abs_flag"] is not None and row["status"] not in
                    ("REGRESSION", "IMPROVED")
                    and abs(delta) >= opts["abs_flag"]):
                advisories.append({"code": "A3", "kind": "absolute_swing",
                                   "key": key,
                                   "detail": f"|Δ| {fmt(abs(delta))} >= "
                                             f"--abs-flag "
                                             f"{opts['abs_flag']:g}"})
        rows.append(row)
    rows.sort(key=lambda r: (TIERS.get(r["status"].lower(), 5),
                             -(abs(r["pct"]) if r["pct"] is not None
                               else math.inf), r["key"]))
    findings.sort(key=lambda f: (f["code"], f["key"]))
    advisories.sort(key=lambda a: (a["code"], a["key"]))
    return {"rows": rows, "added": added, "removed": removed,
            "findings": findings, "advisories": advisories,
            "counts": {"paired": len(rows), "added": len(added),
                       "removed": len(removed),
                       "regressions": sum(1 for f in findings
                                          if f["code"] == "G1"),
                       "improvements": sum(1 for a in advisories
                                           if a["code"] == "A1"),
                       "noise": sum(1 for a in advisories
                                    if a["code"] == "A2")}}


def render_md(payload: dict[str, Any], opts: dict[str, Any]) -> str:
    rows, cnt = payload["rows"], payload["counts"]
    lines = [f"# Eval Delta Summary — {opts['title']}", ""]
    lines += [f"- Baseline: `{esc(opts['baseline_rel'])}`",
              f"- Candidate: `{esc(opts['candidate_rel'])}`",
              f"- Thresholds: regression ±{opts['threshold']:g}% | improve "
              f"±{opts['improve']:g}% | noise ±{opts['noise']:g}%"
              + (f" | abs-swing {opts['abs_flag']:g}"
                 if opts["abs_flag"] is not None else ""), ""]
    verdict = "FINDINGS" if payload["findings"] else "CLEAN"
    lines += [f"**Verdict: {verdict}** — {cnt['paired']} paired metrics, "
              f"{cnt['regressions']} regressions (G1), "
              f"{cnt['improvements']} improvements (A1), "
              f"{cnt['noise']} inside noise (A2), "
              f"{cnt['added'] + cnt['removed']} unpaired keys (G2).", ""]
    lines += ["## Metric deltas", ""]
    lines += ["| metric | baseline | candidate | Δ | Δ% | better | status |",
              "|---|---:|---:|---:|---:|---|---|"]
    shown = rows if opts["max_rows"] <= 0 else rows[:opts["max_rows"]]
    for r in shown:
        pct = "n/a (0→" + fmt(r["candidate"]) + ")" if r["pct"] is None \
            else fmt_pct(r["pct"])
        lines.append(f"| `{esc(r['key'])}` | {fmt(r['baseline'])} | "
                     f"{fmt(r['candidate'])} | {fmt(r['delta'])} | {pct} | "
                     f"{r['direction']} | {r['status']} |")
    if len(shown) < len(rows):
        lines.append(f"| … | | | | | | ({len(rows) - len(shown)} more rows "
                     "in JSON sidecar) |")
    lines.append("")
    if cnt["added"] or cnt["removed"]:
        lines += ["## Structural drift", "",
                  "| key | present only in |", "|---|---|"]
        for k in payload["added"]:
            lines.append(f"| `{esc(k)}` | candidate |")
        for k in payload["removed"]:
            lines.append(f"| `{esc(k)}` | baseline |")
        lines.append("")
    if payload["findings"]:
        lines += ["## Findings", ""]
        for f in payload["findings"]:
            lines.append(f"- **{f['code']}** `{esc(f['key'])}` — "
                          f"{esc(f['detail'])}")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories", ""]
        for a in payload["advisories"]:
            lines.append(f"- {a['code']} `{esc(a['key'])}` — "
                          f"{esc(a['detail'])}")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="baseline vs candidate benchmark JSON -> reproducible "
                    "Markdown delta tables (offline stdlib)")
    ap.add_argument("--baseline", required=True, type=Path)
    ap.add_argument("--candidate", required=True, type=Path)
    ap.add_argument("--title", default="baseline vs candidate")
    ap.add_argument("--threshold-pct", type=float, default=5.0)
    ap.add_argument("--improve-pct", type=float, default=None,
                    help="default: --threshold-pct")
    ap.add_argument("--noise-pct", type=float, default=0.5)
    ap.add_argument("--abs-flag", type=float, default=None)
    ap.add_argument("--higher-better", action="append", default=[],
                    metavar="DOT.PATH")
    ap.add_argument("--lower-better", action="append", default=[],
                    metavar="DOT.PATH")
    ap.add_argument("--max-rows", type=int, default=0,
                    help="cap delta-table rows (0 = all)")
    ap.add_argument("--md", action="store_true",
                    help=f"write reports/{REPORT_STEM}.md + .json instead of "
                         "stdout")
    ap.add_argument("--json", action="store_true",
                    help="machine-readable payload on stdout")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also affect the exit code")
    args = ap.parse_args(argv)

    for name in ("threshold_pct", "improve_pct", "noise_pct"):
        val = getattr(args, name)
        if val is not None and val <= 0:
            print(f"ERROR: --{name.replace('_', '-')} must be > 0",
                  file=sys.stderr)
            return 2
    if args.abs_flag is not None and args.abs_flag <= 0:
        print("ERROR: --abs-flag must be > 0", file=sys.stderr)
        return 2
    if args.max_rows < 0:
        print("ERROR: --max-rows must be >= 0", file=sys.stderr)
        return 2

    out_dir = REPO / "reports"
    for p in (args.baseline, args.candidate):
        if any(rp == b or rp.is_relative_to(b) for b in BANNED_ROOTS
               for rp in {p, p.resolve()}):
            print(f"ERROR: {p} is inside a banned tree", file=sys.stderr)
            return 3
        if not p.is_file():
            print(f"ERROR: no such file: {p}", file=sys.stderr)
            return 2

    opts = {
        "title": args.title,
        "threshold": args.threshold_pct,
        "improve": args.improve_pct if args.improve_pct is not None
        else args.threshold_pct,
        "noise": args.noise_pct,
        "abs_flag": args.abs_flag,
        "higher": set(args.higher_better),
        "lower": set(args.lower_better),
        "max_rows": args.max_rows,
        "baseline_rel": rel_display(args.baseline),
        "candidate_rel": rel_display(args.candidate),
    }
    try:
        base = numeric_leaves(load_object(args.baseline))
        cand = numeric_leaves(load_object(args.candidate))
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    payload = compare(base, cand, opts)
    if not payload["rows"]:
        print("ERROR: zero shared numeric leaves between the two files",
              file=sys.stderr)
        return 2

    doc = {
        "schema": SCHEMA,
        "inputs": {"baseline": opts["baseline_rel"],
                   "candidate": opts["candidate_rel"]},
        "params": {"title": args.title, "threshold_pct": opts["threshold"],
                   "improve_pct": opts["improve"], "noise_pct": opts["noise"],
                   "abs_flag": opts["abs_flag"], "max_rows": args.max_rows,
                   "higher_better": sorted(opts["higher"]),
                   "lower_better": sorted(opts["lower"]),
                   "strict": args.strict},
        "counts": payload["counts"],
        "rows": payload["rows"],
        "structural": {"added": payload["added"],
                       "removed": payload["removed"]},
        "findings": payload["findings"],
        "advisories": payload["advisories"],
    }
    md = render_md(payload, opts)
    rc = 1 if (payload["findings"]
               or (args.strict and payload["advisories"])) else 0

    if args.md:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{REPORT_STEM}.md").write_text(md, encoding="utf-8")
        (out_dir / f"{REPORT_STEM}.json").write_text(
            json.dumps(doc, indent=1, ensure_ascii=True) + "\n",
            encoding="utf-8")
        print(f"wrote reports/{REPORT_STEM}.md + .json")
    if args.json:
        print(json.dumps(doc, indent=1, ensure_ascii=True))
    elif not args.md:
        sys.stdout.write(md)
    return rc


if __name__ == "__main__":
    sys.exit(main())
