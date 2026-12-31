#!/usr/bin/env python3
"""case_study_metric_table_cli.py — eval summary JSON -> Markdown comparison table.

Wave 261 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
30s case-study explainers need an on-screen metric comparison per study, and
the case-study pages want the same table in prose — hand-retyped numbers are
how claims drift from runs/).

Family position: diff_eval_results.py (w290) diffs TWO files metric-by-metric
(pairwise regression); validate_eval_runs.py (w283) bounds-checks every run
(schema); build_metrics_index.py indexes metric NAMES. Neither renders an
N-way side-by-side table — this CLI is the N-file join + GFM renderer.

INPUT: explicit ``--run FILE`` (repeatable) and/or a directory scanned for
``*/results.json`` + ``*/result.json`` (default ``runs/``). The numeric
columns are the INTERSECTION of the selected files' numeric dot-path leaves
(ints coerce; bools/lists/strings/None never metrics — same leaf law as
diff_eval_results.numeric_leaves). Live census 2026-12-24: the headline
block intersection over the 18 headline-carrying runs is EMPTY, so broad
auto scans legitimately yield zero columns -> use ``--metric`` to pin the
exact set, or select the comparable family. ``--metric DOT.PATH`` (repeatable)
overrides the intersection; a metric missing in some file renders an em dash
(T1 advisory).

LAWS / advisories (pinned by tests/test_wave261_case_study_metric_table_cli.py):
  T1 metric_missing_cell  — --metric column absent from a file's leaves ->
      em dash cell. ADVISORY (never flips rc).
  T2 best_value_tie       — the best value in a column is held by >1 file ->
      all tied cells bolded. ADVISORY.
  T3 label_collision      — two files derive the same row label -> suffix
      `` (2)``… so the table stays readable. ADVISORY.
  InputLaw -> rc 2: repo root missing; zero inputs found; explicit --run
      missing/not-a-file; a JSON file fails to parse or is not a dict WHEN
      EXPLICITLY named (auto-scan bad JSON is skipped with a census counter,
      live corpus has 2 such legacy files).
  rc 0 otherwise (advisories never fail CI; findings concept N/A — a table
  is a renderer, not a gate).

FORMATTING (GFM-safe, deterministic, zero clock):
  - labels sanitize ``|`` -> ``\\|``, strip CR/newlines/tab (a raw pipe in a
    cell breaks the table: https://codetools.run/blog/markdown-tables-syntax-guide/ );
  - numbers: non-finite skipped; int-valued -> bare int; else rounded to
    ``--decimals`` (default 4) with trailing zeros stripped (0.9000 -> 0.9);
  - direction: last dot-segment containing loss|error|drift|latency|mae|cost|
    wrong|missed|overhead|tokens -> LOWER is better, else higher (same keyword
    law as diff_eval_results.py); best cell(s) per column wrapped ``**x**``
    — bold-the-best is the standard benchmark-table reading shortcut;
  - rows sorted by label, columns sorted by path; byte-identical re-runs.

Stdlib only, read-only on inputs (writes only --md-out/--json-out).

Usage::

    python3 scripts/case_study_metric_table_cli.py
    python3 scripts/case_study_metric_table_cli.py --run runs/vlm-grounding-eval/results.json --run runs/judge-compare/results.json
    python3 scripts/case_study_metric_table_cli.py --metric headline.grounding_accuracy --metric n_cases
    python3 scripts/case_study_metric_table_cli.py --no-best --decimals 2 --json
    python3 scripts/case_study_metric_table_cli.py --md-out r.md --json-out r.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent

OUT_SCHEMA = "l3-portfolio/case-study-metric-table/v1"
DEFAULT_RUNS_DIR = "runs"
RESULT_NAMES = ("results.json", "result.json")

_LOWER_KEYWORDS = (
    "loss", "error", "drift", "latency", "mae", "cost",
    "wrong", "missed", "overhead", "tokens",
)

EM_DASH = "—"


def _rel(p: Path, repo: Path) -> str:
    try:
        return str(p.relative_to(repo))
    except ValueError:
        return str(p)


def numeric_leaves(obj: Any, prefix: str = "") -> Dict[str, float]:
    """Numeric scalar leaves as dot-path -> float (diff_eval_results law):
    dicts recurse; lists/bools/strings/None contribute nothing."""
    out: Dict[str, float] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(numeric_leaves(v, "%s.%s" % (prefix, k) if prefix else str(k)))
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, (int, float)):
        out[prefix] = float(obj)
    return out


def lower_is_better(path: str) -> bool:
    seg = path.rsplit(".", 1)[-1].lower()
    return any(k in seg for k in _LOWER_KEYWORDS)


def _label(doc: Dict[str, Any], path: Path) -> str:
    for key in ("study", "title", "name"):
        v = doc.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return path.parent.name


def sanitize_label(text: str) -> str:
    return (text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
            .replace("|", "\\|").strip())


def fmt_number(v: float, decimals: int) -> str:
    if math.isnan(v) or math.isinf(v):
        return EM_DASH
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    s = ("%.*f" % (decimals, v)).rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def discover_inputs(repo: Path, runs_dir: str) -> Tuple[List[Path], int]:
    """(sorted run JSON files under dir/*/RESULT_NAMES, bad_json_skipped)."""
    root = (repo / runs_dir) if not Path(runs_dir).is_absolute() else Path(runs_dir)
    files: List[Path] = []
    skipped = 0
    if not root.is_dir():
        return files, skipped
    for name in RESULT_NAMES:
        for f in sorted(root.glob("*/" + name)):
            if f.is_file():
                try:
                    d = json.loads(f.read_text(encoding="utf-8"))
                    if not isinstance(d, dict):
                        skipped += 1
                        continue
                    files.append(f)
                except (OSError, ValueError):
                    skipped += 1
    return files, skipped


def load_runs(explicit: List[str], repo: Path, runs_dir: str
              ) -> Tuple[List[Tuple[str, Path, Dict[str, float]]], int, List[str]]:
    """[(label, path, leaves)], auto_skipped_bad_json, warnings."""
    picked: List[Path] = []
    warnings: List[str] = []
    for s in explicit:
        p = Path(s)
        p = p if p.is_absolute() else (repo / p)
        if not p.is_file():
            raise ValueError("explicit --run is not a file: %s" % _rel(p, repo))
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("explicit --run unreadable/invalid JSON %s: %s"
                             % (_rel(p, repo), exc)) from exc
        if not isinstance(doc, dict):
            raise ValueError("explicit --run is not a JSON object: %s" % _rel(p, repo))
        picked.append(p)
    skipped = 0
    if not explicit:
        picked, skipped = discover_inputs(repo, runs_dir)
    rows: List[Tuple[str, Path, Dict[str, float]]] = []
    seen: Dict[str, int] = {}
    for p in picked:
        doc = json.loads(p.read_text(encoding="utf-8"))
        leaves = numeric_leaves(doc)
        label = _label(doc, p)
        if label in seen:
            seen[label] += 1
            label = "%s (%d)" % (label, seen[label])
            warnings.append({"law": "T3", "kind": "label_collision",
                             "detail": "duplicate row label %r suffixed to %r"
                                       % (_label(doc, p), label)})
        else:
            seen[label] = 1
        rows.append((label, p, leaves))
    return rows, skipped, warnings


def build_table(rows, metrics: Optional[List[str]], decimals: int, bold_best: bool
                ) -> Tuple[List[str], List[List[str]], Dict[str, Any], List[Dict[str, str]]]:
    """(column paths, rendered table lines incl. header/sep, payload table dict, advisories)."""
    advisories: List[Dict[str, str]] = []
    if metrics is None:
        cols: Optional[set] = None
        for _lab, _p, leaves in rows:
            cols = set(leaves) if cols is None else (cols & set(leaves))
        columns = sorted(cols or [])
    else:
        columns = sorted(set(metrics))
        for m in columns:
            missing = [lab for lab, _p, lv in rows if m not in lv]
            if missing:
                advisories.append({
                    "law": "T1", "kind": "metric_missing_cell",
                    "detail": "%s absent from %d file(s): %s"
                              % (m, len(missing), ", ".join(sorted(missing)))})
    header = ["case study"] + columns
    lines: List[List[str]] = [header]
    best_note: List[str] = []
    winners: Dict[str, set] = {}
    if bold_best and columns:
        for m in columns:
            vals = {lab: lv[m] for lab, _p, lv in rows if m in lv}
            if not vals:
                continue
            finite = {k: v for k, v in vals.items()
                      if not (math.isnan(v) or math.isinf(v))}
            if not finite:
                continue
            pick = min if lower_is_better(m) else max
            top = pick(finite.values())
            won = {k for k, v in finite.items() if v == top}
            winners[m] = won
            if len(won) > 1:
                advisories.append({
                    "law": "T2", "kind": "best_value_tie",
                    "detail": "%s best value %s tied across %d files"
                              % (m, fmt_number(top, decimals), len(won))})
    for lab, _p, leaves in sorted(rows, key=lambda r: r[0]):
        cells = [sanitize_label(lab)]
        for m in columns:
            if m not in leaves:
                cells.append(EM_DASH)
                continue
            txt = fmt_number(leaves[m], decimals)
            if bold_best and txt != EM_DASH and lab in winners.get(m, ()):
                txt = "**%s**" % txt
            cells.append(txt)
        lines.append(cells)
    sep = ["---"] + ["---:" for _m in columns]
    lines.insert(1, sep)
    table = {"columns": columns,
             "rows": [{"label": row[0],
                       "cells": {c: row[1 + i] for i, c in enumerate(columns)}}
                      for row in lines[2:]],
             "best_per_column": {m: sorted(w) for m, w in sorted(winners.items())}}
    advisories.sort(key=lambda a: (a["law"], a["detail"]))
    return columns, lines, table, advisories


def render_md(lines: List[List[str]], notes: List[str]) -> str:
    out = ["# Case-study metric comparison", ""]
    out.extend("| " + " | ".join(row) + " |" for row in lines)
    out.append("")
    if notes:
        out.append("Notes:")
        out.extend("- %s" % n for n in notes)
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--run", action="append", dest="runs", default=[],
                    help="explicit eval JSON file (repeatable); overrides scan")
    ap.add_argument("--runs-dir", default=DEFAULT_RUNS_DIR,
                    help="scan dir/*/results.json + dir/*/result.json")
    ap.add_argument("--metric", action="append", dest="metrics", default=None,
                    help="force exact dot-path column set (repeatable)")
    ap.add_argument("--decimals", type=int, default=4)
    ap.add_argument("--no-best", action="store_true",
                    help="disable bold-best marking")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    if not repo.is_dir():
        print("INPUT-LAW: repo root is not a directory: %s" % repo, file=sys.stderr)
        return 2
    try:
        rows, skipped, load_warn = load_runs(args.runs, repo, args.runs_dir)
    except ValueError as exc:
        print("INPUT-LAW: %s" % exc, file=sys.stderr)
        return 2
    if not rows:
        print("INPUT-LAW: zero eval JSON files (scan %s/*/[%s])"
              % (args.runs_dir, "|".join(RESULT_NAMES)), file=sys.stderr)
        return 2
    columns, lines, table, advisories = build_table(
        rows, args.metrics, args.decimals, not args.no_best)
    advisories = sorted(advisories + load_warn, key=lambda a: (a["law"], a["detail"]))
    notes: List[str] = []
    if not columns:
        notes.append("zero shared numeric columns across %d files — pass "
                     "--metric to pin the exact set" % len(rows))
    notes.extend("%s: %s" % (a["kind"], a["detail"]) for a in advisories)
    md = render_md(lines, notes)
    payload = {
        "schema": OUT_SCHEMA, "repo": repo.resolve().name,
        "inputs": [
            {"label": lab, "path": _rel(p, repo), "n_metrics": len(lv)}
            for lab, p, lv in sorted(rows, key=lambda r: r[0])],
        "census": {"files": len(rows), "columns": len(columns),
                   "auto_skipped_bad_json": skipped,
                   "advisory_count": len(advisories)},
        "table": table, "advisories": advisories,
    }
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
