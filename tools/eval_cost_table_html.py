#!/usr/bin/env python3
"""eval_cost_table_html.py — model-pricing tier comparison table (JSON -> HTML).

Schema: l3-portfolio/eval-cost-table/v1

    {
      "schema": "l3-portfolio/eval-cost-table/v1",
      "title": "optional — falls back to --title / DEFAULT_TITLE",
      "workload": {
        "input_tokens_per_task": 1000,     # > 0, finite, required
        "output_tokens_per_task": 250,     # > 0, finite, required
        "tasks": 1000                      # > 0, finite, required
      },
      "tiers": [                           # >= 1
        {
          "name": "mid-tier",              # non-blank string, UNIQUE
          "input_usd_per_1m": 1.6,         # >= 0 finite (0 legal: a free tier)
          "output_usd_per_1m": 3.2,        # >= 0 finite
          "accuracy_pct": 88.2,            # 0..100 finite (0 legal: unrated)
          "context_window_k": 200,         # non-negative INT (bool is not an int)
          "notes": "string OR list of strings"   # optional
        }
      ]
    }

Wave 107 (neon_1_ci_portfolio), 2026-12-21. Standalone: pure stdlib
(argparse, json, math, html, sys, pathlib), offline, no clock, no RNG, no
hostname. Output is an accessible dark-theme HTML table with ZERO external
references — no <link>, no <script>, no src=, no @import, no url(, and not one
occurrence of the substring "http" anywhere in the document.

THE GAP THIS FILLS. The shipped siblings already own the neighbouring shapes:
``control_evidence_matrix_html.py`` (wave 97) is a CONTROL x EVIDENCE status
matrix, ``cost_breakdown_stacked_bar.py`` (wave 96) is a CSV -> stacked-BAR
chart, ``latency_cost_scatter.py`` is an SVG scatter, and
``csv_pareto_scatter_html.py`` (waves 94/106) plots one CSV -> one inline SVG.
None of them derives a per-task money figure from separate input and output
token prices, which is the whole job of a pricing-tier comparison: the reader
wants "what does THIS workload cost on tier X", not a chart of a price they
already know. So this tool's leverage is in the DERIVED columns, and the table
is the delivery vehicle.

LAWS (all pinned in tools/test_eval_cost_table_html.py):

- SPEC law — exact SCHEMA string; a workload with all three fields > 0 and
  finite; >= 1 tier; unique non-blank names; prices >= 0 finite (0 is legal, so
  a free tier can appear); accuracy in [0, 100] (0 is legal and means *unrated*,
  never "free"); context_window_k a non-negative int (bool is rejected even
  though isinstance says int); notes a string or a list of strings.
- BLAME-ONCE law — a tier is blamed once, first failure wins, in the fixed
  order record -> name -> duplicate -> price -> accuracy -> context -> notes.
  One bad price cannot produce three violations. A blank name is ``bad_name``,
  never ``duplicate_name``.
- ORDER law — input order is row order; nothing is ever sorted. Ties on a
  marker go to the FIRST row (first-wins), and that is disclosed in the legend.
- MONEY law — every money cell carries a `$` (never a bare number), and each
  column keeps ONE precision for every row: per-task 4dp, per-1k and run cost
  2dp, thousands separators at >= 1,000. No trailing-zero trimming, because a
  trimmed column stops being a column.
- UNDEFINED-RATIO law — cost per accuracy point is `per_1k / accuracy`, and an
  unrated tier (accuracy 0) renders EM DASH, never `0`, never `inf`, never `nan`
  — and is excluded from the best-value marker.
- MARKER law — `cheapest` = argmin cost per 1k tasks; `best_value` = argmin
  cost per accuracy point among rated tiers. A tier can hold both (printed as
  the word "both"), and the two markers DIVERGE whenever the cheapest tier is
  badly rated: that divergence is the reason both columns exist.
- FINDING-vs-VIOLATION law — an unusable doc (bad JSON, wrong schema, broken
  workload, zero valid tiers) is rc 2 and writes NOTHING. Everything else is a
  violation or a finding and the table IS still written (rc 1). Findings:
  ``free_tier``, ``undefined_value_ratio``, ``no_best_value``, ``single_tier``.
- A11Y TABLE law — <caption> immediately after <table>, <thead>/<tbody>,
  scope="col" on every column header, scope="row" on the tier-name cell of
  every row, the marker as PRINTED TEXT (colour is never the only channel),
  numeric cells right-aligned with tabular figures, a role="status" summary,
  and multi-value notes as a nested <ul><li> rather than comma-separated text.
- LEAK law — the document contains neither the input path, the output path,
  nor the home directory.

Research anchors (live, via ops/research/search_hub.py):
- https://www.aiocompatible.com/blog/structure-product-comparison-tables-llm-parsing
  — semantic <thead>/<tbody>/<th>; scope="col" vs scope="row"; a <caption>
  immediately after the opening <table>; currency symbols on EVERY price cell
  ("$299, not 299 dollars"); one consistent unit and format per column; nested
  <ul><li> for multi-value cells. All six are pinned.
- https://www.w3.org/WAI/tutorials/tables/ (W3C WAI table tutorials) — the
  caption/scope/summary trio this tool's A11Y law encodes.
- https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/caption
  — ``<caption>`` gives the table its ACCESSIBLE NAME, so it is rendered and
  never optional decoration.
- https://sajjad.me/blog/designing-readable-tables — real table markup with
  ``th`` + ``scope`` + ``caption``, and a wide table scrolls inside a LABELLED
  container instead of overflowing the page. Hence the ``.ect-scroll`` wrapper:
  ``tabindex="0"``, ``role="group"``, an ``aria-label``, ``overflow-x:auto``.
- https://iuntsevich.cz/en/blog/html-pricing-comparison-table-screen-reader-accessibility
  — a pricing/comparison table is read row by row, so EVERY row must compare the
  SAME parameter. That is why the workload is disclosed once and every derived
  column is computed from it, never per row.
"""

from __future__ import annotations

import argparse
import html as _html
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/eval-cost-table/v1"
HTML_NAME = "table.html"
JSON_NAME = "results.json"
DEFAULT_TITLE = "Eval cost comparison — model pricing tiers"
_TOOLS = Path(__file__).resolve().parent
DEFAULT_INPUT = _TOOLS / "eval_cost_table_example.json"
DEFAULT_OUT = _TOOLS.parent / "runs" / "eval-cost-table"

WORKLOAD_FIELDS: Tuple[str, ...] = (
    "input_tokens_per_task", "output_tokens_per_task", "tasks")
DP_PER_TASK = 4
DP_MONEY = 2
EM_DASH = "\u2014"

BG = "#0d1117"
PANEL = "#161b22"
FG = "#e6e7e3"
MUTED = "#9aa4b2"
BORDER = "#30363d"
ACCENT = "#58a6ff"
GOOD = "#3fb950"
WARN = "#d29922"

COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("tier", "Tier"),
    ("input_usd_per_1m", "Input $ / 1M tokens"),
    ("output_usd_per_1m", "Output $ / 1M tokens"),
    ("context_window_k", "Context window"),
    ("accuracy_pct", "Benchmark accuracy"),
    ("cost_usd_per_task", "Cost / task"),
    ("cost_usd_per_1k_tasks", "Cost / 1k tasks"),
    ("run_cost_usd", "Run cost (this workload)"),
    ("cost_per_accuracy_point_usd", "Cost / accuracy point"),
    ("markers", "Markers"),
)


# ------------------------------------------------------------------ helpers
def esc(value: object) -> str:
    return _html.escape(str(value), quote=True)


def _is_num(x: object) -> bool:
    """A real, finite number. bool is NOT a number here."""
    return (isinstance(x, (int, float)) and not isinstance(x, bool)
            and math.isfinite(x))


def _is_int(x: object) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def money(x: float, dp: int) -> str:
    """'$' + fixed-precision, thousands-separated. NEVER trimmed: a column
    keeps one precision for every row, so the numbers stay comparable."""
    return "$" + f"{x:,.{dp}f}"


def pct(x: float) -> str:
    return f"{x:.1f}%"


def _first_argmin(pairs: List[Tuple[str, float]]) -> Optional[str]:
    """Name of the first minimum. Ties go to the earliest row (ORDER law)."""
    if not pairs:
        return None
    best_name, best_val = pairs[0]
    for name, val in pairs[1:]:
        if val < best_val:
            best_name, best_val = name, val
    return best_name


# -------------------------------------------------------------------- parse
def parse_input(payload: object) -> Tuple[Optional[Dict[str, float]],
                                          List[Dict[str, Any]],
                                          List[Tuple[str, str]],
                                          List[str]]:
    """Validate a document. Returns (workload, valid_tiers, violations,
    findings). A tier is blamed ONCE — first failure in the fixed order wins."""
    violations: List[Tuple[str, str]] = []
    findings: List[str] = []

    if not isinstance(payload, dict):
        return None, [], [("bad_doc", "-")], findings
    if payload.get("schema") != SCHEMA:
        violations.append(("bad_schema", str(payload.get("schema"))))
        return None, [], violations, findings

    # ---- workload: all three fields required, > 0, finite
    raw_wl = payload.get("workload")
    workload: Optional[Dict[str, float]] = None
    if not isinstance(raw_wl, dict):
        violations.append(("bad_workload", "-"))
    else:
        workload = {}
        for field in WORKLOAD_FIELDS:
            value = raw_wl.get(field)
            if not _is_num(value) or value <= 0:
                violations.append(("bad_workload", field))
                workload = None
                break
            workload[field] = float(value)

    raw_tiers = payload.get("tiers")
    tiers: List[Dict[str, Any]] = []
    if not isinstance(raw_tiers, list) or not raw_tiers:
        violations.append(("empty_input", "-"))
        return workload, [], violations, findings

    seen_names: List[str] = []
    for index, raw in enumerate(raw_tiers):
        if not isinstance(raw, dict):
            violations.append(("bad_tier_record", str(index)))
            continue
        name = raw.get("name")
        if not isinstance(name, str) or not name.strip():
            violations.append(("bad_name", str(index)))
            continue
        name = name.strip()
        if name in seen_names:
            violations.append(("duplicate_name", name))
            continue
        bad = _bad_tier_field(raw, name)
        if bad is not None:
            violations.append(bad)
            continue
        seen_names.append(name)
        tiers.append({
            "name": name,
            "input_usd_per_1m": float(raw["input_usd_per_1m"]),
            "output_usd_per_1m": float(raw["output_usd_per_1m"]),
            "accuracy_pct": float(raw["accuracy_pct"]),
            "context_window_k": int(raw["context_window_k"]),
            "notes": raw.get("notes"),
        })

    if len(tiers) == 1:
        findings.append("single_tier")
    if any(t["input_usd_per_1m"] == 0 and t["output_usd_per_1m"] == 0
           for t in tiers):
        findings.append("free_tier")
    if any(t["accuracy_pct"] == 0 for t in tiers):
        findings.append("undefined_value_ratio")
    if not any(t["accuracy_pct"] > 0 for t in tiers):
        findings.append("no_best_value")

    violations.sort(key=lambda v: (v[0], v[1]))
    return workload, tiers, violations, findings


def _bad_tier_field(raw: Dict[str, Any], name: str) -> Optional[Tuple[str, str]]:
    """The FIRST failing field of a tier, in the fixed blame order."""
    for field in ("input_usd_per_1m", "output_usd_per_1m"):
        value = raw.get(field)
        if not _is_num(value) or value < 0:
            return ("bad_price", f"{name}:{field}")
    accuracy = raw.get("accuracy_pct")
    if not _is_num(accuracy) or accuracy < 0 or accuracy > 100:
        return ("bad_accuracy", f"{name}:accuracy_pct")
    context = raw.get("context_window_k")
    if not _is_int(context) or context < 0:
        return ("bad_context", f"{name}:context_window_k")
    notes = raw.get("notes")
    if notes is not None:
        ok = isinstance(notes, str)
        if isinstance(notes, list):
            ok = all(isinstance(n, str) and n.strip() for n in notes)
        if not ok:
            return ("bad_notes", f"{name}:notes")
    return None


# ------------------------------------------------------------------- derive
def derive(tier: Dict[str, Any], workload: Dict[str, float]) -> Dict[str, Any]:
    """The derived money columns. Pure arithmetic on the two price fields and
    the disclosed workload — no rounding until render time, so the envelope
    carries full precision and the HTML owns the formatting."""
    in_tokens = workload["input_tokens_per_task"]
    out_tokens = workload["output_tokens_per_task"]
    tasks = workload["tasks"]
    per_task = (in_tokens * tier["input_usd_per_1m"]
                + out_tokens * tier["output_usd_per_1m"]) / 1_000_000
    per_1k = per_task * 1000.0
    ratio: Optional[float] = None
    if tier["accuracy_pct"] > 0:
        ratio = per_1k / tier["accuracy_pct"]
    return {
        "name": tier["name"],
        "input_usd_per_1m": tier["input_usd_per_1m"],
        "output_usd_per_1m": tier["output_usd_per_1m"],
        "accuracy_pct": tier["accuracy_pct"],
        "context_window_k": tier["context_window_k"],
        "notes": tier["notes"],
        "cost_usd_per_task": per_task,
        "cost_usd_per_1k_tasks": per_1k,
        "run_cost_usd": per_task * tasks,
        "cost_per_accuracy_point_usd": ratio,
        "free_tier": (tier["input_usd_per_1m"] == 0
                      and tier["output_usd_per_1m"] == 0),
        "rated": tier["accuracy_pct"] > 0,
        "markers": [],
    }


def build_report(doc: object, title: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Full envelope, or None when the doc is unusable (rc 2 path)."""
    workload, tiers, violations, findings = parse_input(doc)
    if workload is None or not tiers:
        return None
    rows = [derive(t, workload) for t in tiers]

    cheapest = _first_argmin([(r["name"], r["cost_usd_per_1k_tasks"]) for r in rows])
    best_value = _first_argmin(
        [(r["name"], r["cost_per_accuracy_point_usd"]) for r in rows
         if r["cost_per_accuracy_point_usd"] is not None])
    for r in rows:
        markers = []
        if r["name"] == cheapest:
            markers.append("cheapest")
        if r["name"] == best_value:
            markers.append("best_value")
        r["markers"] = markers
        if len(markers) == 2:
            r["markers"] = ["both"]

    resolved_title = title if (isinstance(title, str) and title.strip()) else (
        doc.get("title") if isinstance(doc, dict)
        and isinstance(doc.get("title"), str) and doc.get("title").strip()
        else DEFAULT_TITLE)
    resolved_title = resolved_title.strip()

    accuracies = [r["accuracy_pct"] for r in rows if r["rated"]]
    return {
        "schema": SCHEMA,
        "title": resolved_title,
        "workload": workload,
        "tiers": rows,
        "cheapest": cheapest,
        "best_value": best_value,
        "totals": {
            "tiers": len(rows),
            "free_tiers": sum(1 for r in rows if r["free_tier"]),
            "unrated_tiers": sum(1 for r in rows if not r["rated"]),
            "run_cost_usd_total": sum(r["run_cost_usd"] for r in rows),
            "accuracy_range_pct": ([min(accuracies), max(accuracies)]
                                   if accuracies else None),
        },
        "violations": [list(v) for v in violations],
        "findings": findings,
    }


# ------------------------------------------------------------------- render
STYLE = """
.ect-wrap{background:%(bg)s;color:%(fg)s;font:14px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;padding:16px;border:1px solid %(border)s;border-radius:8px}
.ect-wrap h2{margin:0 0 4px;font-size:18px;color:%(fg)s}
.ect-sub{margin:0 0 12px;color:%(muted)s;font-size:12px}
.ect-summary{margin:0 0 12px;padding:8px 10px;background:%(panel)s;border:1px solid %(border)s;border-radius:6px;color:%(fg)s;font-size:13px}
table.ect{border-collapse:collapse;width:100%%;background:%(panel)s}
table.ect caption{caption-side:top;text-align:left;padding:6px 4px;color:%(muted)s;font-size:12px}
table.ect th,table.ect td{border:1px solid %(border)s;padding:6px 8px;text-align:left;vertical-align:top}
table.ect thead th{background:%(bg)s;color:%(fg)s;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
table.ect tbody th{background:%(bg)s;color:%(fg)s;font-weight:600;white-space:nowrap}
table.ect td.ect-num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
table.ect td.ect-muted{color:%(muted)s}
.ect-badge{display:inline-block;padding:1px 6px;margin:0 4px 2px 0;border-radius:10px;font-size:11px;font-weight:600;border:1px solid}
.ect-badge-cheap{color:%(good)s;border-color:%(good)s}
.ect-badge-value{color:%(accent)s;border-color:%(accent)s}
.ect-badge-both{color:%(warn)s;border-color:%(warn)s}
.ect-notes{margin:4px 0 0;padding-left:16px;color:%(muted)s;font-size:12px;font-weight:400;white-space:normal}
.ect-notes li{margin:0 0 2px}
.ect-legend{margin:12px 0 0;padding:8px 10px;background:%(panel)s;border:1px solid %(border)s;border-radius:6px;color:%(muted)s;font-size:12px}
.ect-legend ul{margin:4px 0 0;padding-left:18px}
.ect-undef{color:%(muted)s}
.ect-scroll{overflow-x:auto;border:1px solid %(border)s;border-radius:6px;padding:2px}
.ect-scroll:focus-visible{outline:2px solid %(accent)s;outline-offset:2px}
""" % {
    "bg": BG, "panel": PANEL, "fg": FG, "muted": MUTED, "border": BORDER,
    "accent": ACCENT, "good": GOOD, "warn": WARN,
}

BADGE_CLASS = {"cheapest": "ect-badge-cheap", "best_value": "ect-badge-value",
               "both": "ect-badge-both"}
BADGE_TEXT = {"cheapest": "cheapest", "best_value": "best value", "both": "both"}


def _note_items(notes: object) -> List[str]:
    if isinstance(notes, str):
        return [notes] if notes.strip() else []
    if isinstance(notes, list):
        return [str(n) for n in notes if str(n).strip()]
    return []


def _num_cell(value: str, extra: str = "") -> str:
    cls = "ect-num" + (f" {extra}" if extra else "")
    return f'<td class="{cls}">{value}</td>'


def render_html(env: Dict[str, Any]) -> str:
    """The document. Deterministic: every value comes from the envelope."""
    wl = env["workload"]
    totals = env["totals"]
    out: List[str] = []
    out.append("<style>" + STYLE + "</style>")
    out.append('<section class="ect-wrap">')
    out.append("<h2>" + esc(env["title"]) + "</h2>")
    out.append(
        '<p class="ect-sub">Workload: {in_t:,g} input + {out_t:,g} output '
        "tokens per task, {tasks:,g} tasks. Prices are USD per 1M tokens. "
        "Derived columns are computed from the disclosed workload; "
        "input order is row order (never sorted).</p>".format(
            in_t=wl["input_tokens_per_task"], out_t=wl["output_tokens_per_task"],
            tasks=wl["tasks"]))

    # ---- role=status summary (printed words, never colour alone)
    parts = ["{n} tiers".format(n=totals["tiers"])]
    if env["cheapest"] is not None:
        cheap = next(r for r in env["tiers"] if r["name"] == env["cheapest"])
        parts.append("cheapest {name} at {amt} per 1k tasks".format(
            name=env["cheapest"],
            amt=money(cheap["cost_usd_per_1k_tasks"], DP_MONEY)))
    if env["best_value"] is not None:
        val = next(r for r in env["tiers"] if r["name"] == env["best_value"])
        parts.append("best value {name} at {amt} per accuracy point".format(
            name=env["best_value"],
            amt=money(val["cost_per_accuracy_point_usd"], DP_MONEY)))
    else:
        parts.append("no best value (every tier is unrated)")
    parts.append("{free} free tier(s)".format(free=totals["free_tiers"]))
    parts.append("workload run cost total {amt}".format(
        amt=money(totals["run_cost_usd_total"], DP_MONEY)))
    out.append('<p class="ect-summary" role="status">' + esc("; ".join(parts))
               + "</p>")

    # ---- the table
    out.append('<div class="ect-scroll" tabindex="0" role="group" '
               'aria-label="Pricing tier comparison table, scrollable '
               'horizontally">')
    out.append('<table class="ect">')
    out.append("<caption>" + esc(env["title"]) + " — "
               + esc("{n} pricing tiers, {cols} columns".format(
                   n=totals["tiers"], cols=len(COLUMNS))) + "</caption>")
    out.append("<thead><tr>")
    for _key, label in COLUMNS:
        out.append('<th scope="col">' + esc(label) + "</th>")
    out.append("</tr></thead><tbody>")

    for row in env["tiers"]:
        out.append("<tr>")
        name_cell = esc(row["name"])
        notes = _note_items(row["notes"])
        if notes:
            name_cell += '<ul class="ect-notes">' + "".join(
                "<li>" + esc(n) + "</li>" for n in notes) + "</ul>"
        out.append('<th scope="row">' + name_cell + "</th>")
        out.append(_num_cell(money(row["input_usd_per_1m"], DP_MONEY)))
        out.append(_num_cell(money(row["output_usd_per_1m"], DP_MONEY)))
        out.append('<td class="ect-num">' + esc(f"{row['context_window_k']}k")
                   + "</td>")
        out.append(_num_cell(pct(row["accuracy_pct"])))
        out.append(_num_cell(money(row["cost_usd_per_task"], DP_PER_TASK)))
        out.append(_num_cell(money(row["cost_usd_per_1k_tasks"], DP_MONEY)))
        out.append(_num_cell(money(row["run_cost_usd"], DP_MONEY)))
        if row["cost_per_accuracy_point_usd"] is None:
            out.append('<td class="ect-num ect-undef" title="undefined: this '
                       'tier is unrated (accuracy 0%)">' + EM_DASH + "</td>")
        else:
            out.append(_num_cell(money(row["cost_per_accuracy_point_usd"],
                                       DP_MONEY)))
        if row["markers"]:
            out.append("<td>" + "".join(
                '<span class="ect-badge {cls}">{txt}</span>'.format(
                    cls=BADGE_CLASS[m], txt=BADGE_TEXT[m])
                for m in row["markers"]) + "</td>")
        else:
            out.append('<td class="ect-muted">' + EM_DASH + "</td>")
        out.append("</tr>")
    out.append("</tbody></table>")
    out.append("</div>")

    # ---- legend
    out.append('<div class="ect-legend"><strong>How to read this table</strong>'
               "<ul>"
               "<li>Cost / task = (input tokens x input price + output tokens "
               "x output price) / 1M, using the disclosed workload.</li>"
               "<li>Cost / 1k tasks = cost per task x 1,000. Run cost = cost "
               "per task x the disclosed task count.</li>"
               "<li>Cost / accuracy point = cost per 1k tasks / benchmark "
               "accuracy. An UNRATED tier (accuracy 0%) shows " + EM_DASH
               + " and is excluded from the best-value marker.</li>"
               "<li>cheapest = lowest cost per 1k tasks; best value = lowest "
               "cost per accuracy point among rated tiers. A tier can be both, "
               "printed as \"both\". Ties go to the FIRST row.</li>"
               "<li>Every money cell carries a $ and every column keeps one "
               "precision, so the numbers stay comparable.</li>"
               "</ul></div>")
    out.append("</section>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------- CLI
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render model-pricing tiers into an accessible dark-theme "
                    "cost comparison HTML table (JSON -> HTML, zero CDN).")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help="the pricing-tier document (default: the committed "
                         "example)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output DIRECTORY; writes table.html + results.json")
    ap.add_argument("--title", default=None, help="heading/caption override")
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout, write no files")
    args = ap.parse_args(argv)

    try:
        raw = args.input.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"eval_cost_table_html: cannot read {args.input}: {exc}",
              file=sys.stderr)
        return 2
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"eval_cost_table_html: bad JSON in {args.input}: {exc}",
              file=sys.stderr)
        return 2

    env = build_report(doc, title=args.title)
    if env is None:
        workload, _tiers, violations, _findings = parse_input(doc)
        kinds = ", ".join(f"{k}={n}" for k, n in violations) or "unusable input"
        print(f"eval_cost_table_html: unusable input ({kinds})", file=sys.stderr)
        return 2

    if args.json:
        sys.stdout.write(json.dumps(env, ensure_ascii=False, indent=1) + "\n")
        return 1 if (env["violations"] or env["findings"]) else 0

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / HTML_NAME).write_text(render_html(env), encoding="utf-8")
    (args.out / JSON_NAME).write_text(
        json.dumps(env, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for finding in env["findings"]:
        print(f"eval_cost_table_html: finding {finding}", file=sys.stderr)
    for kind, name in env["violations"]:
        print(f"eval_cost_table_html: violation {kind}={name}", file=sys.stderr)
    print(f"eval_cost_table_html: wrote {args.out / HTML_NAME} "
          f"({env['totals']['tiers']} tiers)")
    return 1 if (env["violations"] or env["findings"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
