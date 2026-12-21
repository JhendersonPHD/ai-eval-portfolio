#!/usr/bin/env python3
"""Wave 179 (2026-12-21) — interactive dark-theme prompt-ablation matrix HTML report CLI (queue w2540-1).

Standalone, stdlib-only, offline, deterministic: reads a synthetic
prompt-ablation JSON (prompt variant x task category scores), computes row /
column / global statistics, and renders a SELF-CONTAINED accessible dark-theme
HTML heatmap table — zero external CDN, zero network at view time — plus an
inline vanilla-JS layer (row/column crosshair hover, click/Enter cell detail
in an aria-live panel, and a "sort rows by mean" toggle).

Accepted input schema (``l3-portfolio/prompt-ablation-matrix/v1``)::

    {
      "variants":   ["baseline", "cot"],        # optional explicit ROW order
      "categories": ["math", "code"],           # optional explicit COLUMN order
      "cells": [
        {"variant": "baseline", "category": "math", "score": 0.82},
        ...
      ]
    }

A bare top-level LIST of cell records is accepted as ``cells``. Without an
explicit order list, rows/columns keep FIRST-APPEARANCE order (deterministic,
no hash-order dependence). ``score`` must be a real number (bool rejected).

Laws (all pinned by test_prompt_ablation_matrix_pins.py):
  - Violations (deterministically sorted by (kind, variant, category)):
      bad_record       — record is not an object or lacks variant/category/score
      non_numeric_score— score is not int/float (bool is NOT numeric here)
      duplicate        — same (variant, category) seen twice; FIRST wins
      missing_cell     — explicit variants/categories list, combination absent
      empty_input      — zero valid cells after parsing
  - Statistics: per-variant (row) and per-category (column) means, global
    mean, best/worst cell (ties broken by first-appearance order), and
    ``ablation_spread`` = max(row mean) - min(row mean).
  - Color ramp: t = (score - min) / (max - min) over the OBSERVED score
    range, linear RGB interpolation dark-navy #0d1b2a (low) -> bright cyan
    #4cc9f0 (high); flat range (min == max) => t = 0.5 for every cell.
    Cell text color flips to dark on luminance > 0.35 (WCAG-style flip).
  - Accessibility: <caption>, th scope="col"/"row", tabindex + Enter/Space
    activation, aria-live detail panel, legend swatch table, lang="en",
    meta color-scheme dark.
  - Zero-external law: NO http:// or https:// reference anywhere in the
    output (no CDN, no fonts, no images).
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.
  - JSON schema id: l3-portfolio/prompt-ablation-matrix/v1.

Search grounding (search_hub web 2026-12-21): self-contained-HTML report
precedents (momentumfurkan/claude-competitive-intel SKILL.md "heatmap table
(complaint categories x competitors)" in one dependency-free HTML file;
Patsnap "accessible edge table" contract) — heatmap-as-real-table + inline
styles chosen over canvas/SVG so screen readers keep row/column semantics.
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

SCHEMA_ID = "l3-portfolio/prompt-ablation-matrix/v1"

RAMP_LO = (0x0D, 0x1B, 0x2A)  # #0d1b2a dark navy (low score)
RAMP_HI = (0x4C, 0xC9, 0xF0)  # #4cc9f0 bright cyan (high score)
TEXT_DARK = "#0b0e14"
TEXT_LIGHT = "#e6edf3"
LUMA_FLIP = 0.35


# ---------------------------------------------------------------- parsing


def parse_input(payload: object) -> tuple[list[dict], list, list, list[str]]:
    """Return (valid_cells, explicit_variants, explicit_categories, violations).

    valid_cells: list of {"variant", "category", "score"} dicts in
    first-appearance order (duplicates dropped, first wins).
    Violations are dicts {"kind", "variant", "category", "detail"}.
    """
    violations: list[dict] = []
    if isinstance(payload, list):
        raw_cells, variants, categories = payload, None, None
    elif isinstance(payload, dict):
        raw_cells = payload.get("cells")
        variants = payload.get("variants")
        categories = payload.get("categories")
        if raw_cells is None:
            raw_cells = []
        if not isinstance(raw_cells, list):
            violations.append(
                {"kind": "bad_record", "variant": "", "category": "",
                 "detail": "cells is not a list"})
            raw_cells = []
    else:
        violations.append(
            {"kind": "bad_record", "variant": "", "category": "",
             "detail": "top-level input is neither object nor list"})
        raw_cells, variants, categories = [], None, None

    for name, order in (("variants", variants), ("categories", categories)):
        if order is not None and not (
            isinstance(order, list) and all(isinstance(x, str) for x in order)
        ):
            violations.append({"kind": "bad_order_list", "variant": "",
                               "category": "", "detail": f"{name} is not a list of strings"})

    valid: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for rec in raw_cells:
        if not isinstance(rec, dict) or not all(
            k in rec for k in ("variant", "category", "score")
        ):
            violations.append({"kind": "bad_record", "variant": "",
                               "category": "", "detail": "record missing fields"})
            continue
        v, c, s = rec["variant"], rec["category"], rec["score"]
        if not isinstance(v, str) or not isinstance(c, str):
            violations.append({"kind": "bad_record", "variant": str(v),
                               "category": str(c),
                               "detail": "variant/category not strings"})
            continue
        if isinstance(s, bool) or not isinstance(s, (int, float)):
            violations.append({"kind": "non_numeric_score", "variant": v,
                               "category": c, "detail": f"score={s!r}"})
            continue
        key = (v, c)
        if key in seen:
            violations.append({"kind": "duplicate", "variant": v,
                               "category": c, "detail": "first occurrence wins"})
            continue
        seen.add(key)
        valid.append({"variant": v, "category": c, "score": float(s)})

    if variants:
        for v in variants:
            for c in (categories or []):
                if (v, c) not in seen:
                    violations.append({"kind": "missing_cell", "variant": v,
                                       "category": c, "detail": "no score for combination"})

    if not valid:
        violations.append({"kind": "empty_input", "variant": "",
                           "category": "", "detail": "zero valid cells"})

    violations.sort(key=lambda x: (x["kind"], x["variant"], x["category"]))
    return valid, variants, categories, violations


def order_axes(valid: list[dict], variants: list | None,
               categories: list | None) -> tuple[list[str], list[str]]:
    """Row/column order: explicit lists win, else first-appearance order."""
    if variants is None:
        variants = []
        for rec in valid:
            if rec["variant"] not in variants:
                variants.append(rec["variant"])
    if categories is None:
        categories = []
        for rec in valid:
            if rec["category"] not in categories:
                categories.append(rec["category"])
    return list(variants), list(categories)


# ---------------------------------------------------------------- stats


def compute_stats(valid: list[dict], variants: list[str],
                  categories: list[str]) -> dict:
    """Row/column/global means, best/worst cell, ablation spread."""
    by_key = {(r["variant"], r["category"]): r["score"] for r in valid}
    row_means: dict[str, float | None] = {}
    col_means: dict[str, float | None] = {}
    for v in variants:
        scores = [by_key[(v, c)] for c in categories if (v, c) in by_key]
        row_means[v] = sum(scores) / len(scores) if scores else None
    for c in categories:
        scores = [by_key[(v, c)] for v in variants if (v, c) in by_key]
        col_means[c] = sum(scores) / len(scores) if scores else None

    scored = [r for r in valid
              if r["variant"] in row_means and r["category"] in col_means]
    best = worst = None
    if scored:
        # first-appearance order breaks ties deterministically
        best = max(scored, key=lambda r: r["score"])
        worst = min(scored, key=lambda r: r["score"])
    finite = [rm for rm in row_means.values() if rm is not None]
    spread = (max(finite) - min(finite)) if len(finite) >= 2 else 0.0
    all_scores = [r["score"] for r in scored]
    return {
        "row_means": row_means,
        "col_means": col_means,
        "global_mean": sum(all_scores) / len(all_scores) if all_scores else None,
        "best_cell": best,
        "worst_cell": worst,
        "ablation_spread": spread,
    }


# ---------------------------------------------------------------- color


def heat_color(t: float) -> str:
    """Linear RGB interpolation RAMP_LO -> RAMP_HI for t in [0, 1]."""
    t = min(1.0, max(0.0, t))
    rgb = tuple(round(lo + (hi - lo) * t) for lo, hi in zip(RAMP_LO, RAMP_HI))
    return "#%02x%02x%02x" % rgb


def text_color_for(t: float) -> str:
    """Flip cell text to dark when the ramp color is luminous (> LUMA_FLIP)."""
    r, g, b = (int(heat_color(t)[i:i + 2], 16) for i in (1, 3, 5))
    luma = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    return TEXT_DARK if luma > LUMA_FLIP else TEXT_LIGHT


def normalize(scores: list[float]) -> list[float]:
    """t per score over the observed range; flat range => 0.5 everywhere."""
    lo, hi = min(scores), max(scores)
    if hi == lo:
        return [0.5] * len(scores)
    return [(s - lo) / (hi - lo) for s in scores]


# ---------------------------------------------------------------- HTML


def render_html(valid: list[dict], variants: list[str],
                categories: list[str], stats: dict, title: str) -> str:
    by_key = {(r["variant"], r["category"]): r["score"] for r in valid}
    scores = list(by_key.values())
    ts = {(v, c): t for (v, c), t in zip(by_key.keys(), normalize(scores))}
    esc = html.escape

    cells_html: list[str] = []
    for v in variants:
        tds = []
        for c in categories:
            if (v, c) in by_key:
                t = ts[(v, c)]
                bg = heat_color(t)
                fg = text_color_for(t)
                tds.append(
                    f'<td class="cell" data-r="{esc(v)}" data-c="{esc(c)}" '
                    f'tabindex="0" role="gridcell" '
                    f'style="background:{bg};color:{fg}" '
                    f'aria-label="{esc(v)} x {esc(c)}: {by_key[(v, c)]:.4f}">'
                    f'{by_key[(v, c)]:.2f}</td>')
            else:
                tds.append(f'<td class="cell missing" data-r="{esc(v)}" '
                           f'data-c="{esc(c)}" aria-label="{esc(v)} x '
                           f'{esc(c)}: no score">&mdash;</td>')
        row_mean = stats["row_means"].get(v)
        rm = f"{row_mean:.3f}" if row_mean is not None else "&mdash;"
        cells_html.append(
            f'<tr><th scope="row">{esc(v)}</th>{"".join(tds)}'
            f'<td class="stat">{rm}</td></tr>')

    col_stats = "".join(
        f'<td class="stat">{stats["col_means"][c]:.3f}</td>'
        if stats["col_means"].get(c) is not None else '<td class="stat">&mdash;</td>'
        for c in categories)

    legend_swatch = "".join(
        f'<tr><td style="background:{heat_color(t)};color:{text_color_for(t)}">'
        f'&nbsp;</td><td>t = {t:.2f}</td></tr>'
        for t in (0.0, 0.25, 0.5, 0.75, 1.0))

    best, worst = stats["best_cell"], stats["worst_cell"]
    best_txt = (f'{esc(best["variant"])} &times; {esc(best["category"])} = '
                f'{best["score"]:.4f}' if best else "&mdash;")
    worst_txt = (f'{esc(worst["variant"])} &times; {esc(worst["category"])} = '
                 f'{worst["score"]:.4f}' if worst else "&mdash;")
    gmean = (f'{stats["global_mean"]:.4f}'
             if stats["global_mean"] is not None else "&mdash;")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>{esc(title)}</title>
<style>
:root {{ color-scheme: dark; }}
body {{ background: #0b0e14; color: {TEXT_LIGHT}; font-family: system-ui, sans-serif;
       margin: 2rem auto; max-width: 60rem; padding: 0 1rem; }}
h1 {{ font-size: 1.4rem; }}
table.heat {{ border-collapse: collapse; width: 100%; }}
table.heat caption {{ caption-side: top; text-align: left; padding: .5rem 0;
       color: #9fb3c8; }}
table.heat th, table.heat td {{ border: 1px solid #1f2937; padding: .45rem .6rem;
       text-align: center; font-variant-numeric: tabular-nums; }}
table.heat th {{ background: #111827; color: {TEXT_LIGHT}; }}
td.cell {{ cursor: pointer; font-weight: 600; }}
td.cell:focus {{ outline: 3px solid #ffd166; outline-offset: -3px; }}
td.crosshair {{ box-shadow: inset 0 0 0 2px #ffd166; }}
td.missing {{ color: #6b7280; }}
td.stat, th.stat {{ background: #111827; }}
#detail {{ margin: 1rem 0; padding: .75rem 1rem; background: #111827;
       border-left: 4px solid #4cc9f0; min-height: 1.5rem; }}
#sortbtn {{ background: #111827; color: {TEXT_LIGHT}; border: 1px solid #4cc9f0;
       border-radius: .4rem; padding: .5rem .9rem; cursor: pointer; }}
#sortbtn[aria-pressed="true"] {{ background: #4cc9f0; color: {TEXT_DARK}; }}
table.legend td {{ border: 1px solid #1f2937; padding: .2rem .6rem; }}
p.meta {{ color: #9fb3c8; font-size: .9rem; }}
</style>
</head>
<body>
<h1>{esc(title)}</h1>
<p class="meta">Prompt-ablation heatmap &mdash; global mean {gmean};
best cell {best_txt}; worst cell {worst_txt};
ablation spread {stats["ablation_spread"]:.4f}.
Self-contained: no external assets.</p>
<button id="sortbtn" type="button" aria-pressed="false">Sort rows by mean</button>
<div id="detail" role="status" aria-live="polite">Click or press Enter on a cell for details.</div>
<table class="heat" role="grid">
<caption>Scores by prompt variant (rows) &times; task category (columns);
higher is better; &ldquo;Mean&rdquo; columns are computed.</caption>
<thead>
<tr><th scope="col">variant \\ category</th>{"".join(f'<th scope="col">{esc(c)}</th>' for c in categories)}<th scope="col" class="stat">Mean</th></tr>
</thead>
<tbody id="body">
{"".join(cells_html)}
<tr><th scope="row">Mean</th>{col_stats}<td class="stat">&mdash;</td></tr>
</tbody>
</table>
<h2>Legend</h2>
<table class="legend" aria-label="Color ramp legend">
{legend_swatch}
</table>
<script>
(function () {{
  var detail = document.getElementById("detail");
  var cells = Array.prototype.slice.call(document.querySelectorAll("td.cell"));
  function clearCross() {{
    cells.forEach(function (td) {{ td.classList.remove("crosshair"); }});
  }}
  function cross(td) {{
    clearCross();
    var r = td.getAttribute("data-r"), c = td.getAttribute("data-c");
    cells.forEach(function (o) {{
      if (o.getAttribute("data-r") === r || o.getAttribute("data-c") === c) {{
        o.classList.add("crosshair");
      }}
    }});
  }}
  function announce(td) {{
    var v = td.getAttribute("data-r"), c = td.getAttribute("data-c");
    if (td.classList.contains("missing")) {{
      detail.textContent = v + " \\u00d7 " + c + ": no score";
      return;
    }}
    var val = parseFloat(td.textContent);
    var n = cells.filter(function (o) {{ return !o.classList.contains("missing"); }}).length;
    var rank = cells.filter(function (o) {{
      return !o.classList.contains("missing") &&
             parseFloat(o.textContent) > val;
    }}).length + 1;
    detail.textContent = v + " \\u00d7 " + c + " = " + td.textContent.trim() +
      " (rank " + rank + " of " + n + ")";
  }}
  cells.forEach(function (td) {{
    td.addEventListener("mouseenter", function () {{ cross(td); }});
    td.addEventListener("focus", function () {{ cross(td); }});
    td.addEventListener("click", function () {{ announce(td); }});
    td.addEventListener("keydown", function (ev) {{
      if (ev.key === "Enter" || ev.key === " ") {{
        ev.preventDefault();
        announce(td);
      }}
    }});
  }});
  document.querySelector("table.heat").addEventListener("mouseleave", clearCross);
  var btn = document.getElementById("sortbtn");
  var pressed = false;
  btn.addEventListener("click", function () {{
    pressed = !pressed;
    btn.setAttribute("aria-pressed", pressed ? "true" : "false");
    var tbody = document.getElementById("body");
    var rows = Array.prototype.slice.call(tbody.querySelectorAll("tr"));
    var last = rows.pop(); // the computed Mean row stays last
    rows.sort(function (a, b) {{
      if (!pressed) return 0;
      var av = parseFloat(a.querySelector("td.stat").textContent);
      var bv = parseFloat(b.querySelector("td.stat").textContent);
      return (isNaN(av) ? -Infinity : av) - (isNaN(bv) ? -Infinity : bv);
    }});
    if (pressed) rows.reverse();
    rows.forEach(function (r) {{ tbody.insertBefore(r, last); }});
    detail.textContent = pressed
      ? "Rows sorted by mean (descending)."
      : "Row order restored to source order.";
  }});
}})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------- CLI


def build_report(payload: object, title: str) -> tuple[str, list[dict], dict, int]:
    """Parse + stats + render. Returns (html, violations, stats, rc)."""
    valid, variants, categories, violations = parse_input(payload)
    rc = 0
    if violations:
        rc = 2
    if not valid:
        return "", violations, {}, rc
    order_v, order_c = order_axes(valid, variants, categories)
    stats = compute_stats(valid, order_v, order_c)
    return render_html(valid, order_v, order_c, stats, title), violations, stats, rc


def stats_json(stats: dict, violations: list[dict], title: str) -> str:
    def cell(c):
        return None if c is None else {"variant": c["variant"],
                                       "category": c["category"],
                                       "score": c["score"]}
    return json.dumps({
        "schema": SCHEMA_ID,
        "title": title,
        "row_means": stats["row_means"],
        "col_means": stats["col_means"],
        "global_mean": stats["global_mean"],
        "best_cell": cell(stats.get("best_cell")),
        "worst_cell": cell(stats.get("worst_cell")),
        "ablation_spread": stats.get("ablation_spread"),
        "violations": violations,
    }, indent=2, sort_keys=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Prompt-ablation matrix -> self-contained dark-theme "
                    "HTML heatmap report (stdlib only).")
    ap.add_argument("input", type=Path, help="ablation JSON (schema %s)" % SCHEMA_ID)
    ap.add_argument("--out", type=Path, default=None,
                    help="write HTML here (default: stdout)")
    ap.add_argument("--json", action="store_true",
                    help="emit stats JSON instead of HTML")
    ap.add_argument("--title", default="Prompt Ablation Matrix",
                    help="page title")
    args = ap.parse_args(argv)

    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print("error: no such file: %s" % args.input, file=sys.stderr)
        return 1
    except (OSError, json.JSONDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1

    html_text, violations, stats, rc = build_report(payload, args.title)
    if args.json:
        print(stats_json(stats, violations, args.title))
    elif args.out is not None:
        try:
            args.out.write_text(html_text, encoding="utf-8")
        except OSError as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 1
    else:
        sys.stdout.write(html_text)
    if violations and not args.json:
        print("violations: %d (%s)" % (
            len(violations),
            ", ".join(sorted({v["kind"] for v in violations}))),
            file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())