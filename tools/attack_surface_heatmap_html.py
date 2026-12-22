#!/usr/bin/env python3
"""Wave 95 (2026-12-21) — red-team attack-surface coverage heatmap CLI (JSON->HTML).

Standalone, stdlib-only, offline, deterministic: reads a synthetic red-team
coverage census (ATTACK CATEGORY x DEFENSE LAYER test counts) and renders an
accessible dark-theme HTML heatmap TABLE with the count printed in every cell
(colour is never the only channel), row/column totals, a gradient legend, and a
results.json envelope. Zero external references in the output.

Divergence from the wave-192 sibling ``tools/safety_severity_heatmap_svg.py``:
that tool renders category x SEVERITY finding counts into an SVG. This tool
renders category x DEFENSE-LAYER TEST counts into an HTML ``<table>`` (real
header cells with ``scope``), because coverage is a build/audit artefact read
with a screen reader and copy-pasted into reports, not a chart.

Accepted input schema (``l3-portfolio/attack-surface-heatmap/v1``)::

    {
      "title":    "...",                    # optional
      "categories": ["prompt_injection"],   # optional explicit ROW order
      "layers":     ["input_filter"],       # optional explicit COLUMN order
      "tests": [
        {"category": "prompt_injection", "layer": "input_filter", "count": 7},
        ...
      ]
    }

Without an explicit order list, rows/columns keep FIRST-APPEARANCE order
(deterministic, no hash-order dependence — wave-179 law). ``count`` must be a
non-negative int (bools REJECTED; negatives rejected).

Laws (all pinned by tools/test_attack_surface_heatmap_html.py):
  - COUNT-MATRIX law (disclosed divergence from wave-179 missing_cell): an
    absent (category, layer) pair is a ZERO-count cell, NOT a violation —
    coverage is sparse by nature and a zero cell is the finding.
  - duplicate — same (category, layer) twice; FIRST wins.
  - Violations (deterministically sorted by (kind, category, layer)):
      bad_record   — record is not an object or lacks category/layer/count
      bad_count    — count is not an int >= 0 (bool is NOT an int here)
      bad_axis     — categories/layers not a list of non-empty strings
      empty_input  — zero valid tests after parsing
  - Ramp: t = count / max_count over OBSERVED counts (max_count == 0 => flat
    t = 0.5 for every cell — wave-179 flat-range law); linear RGB
    interpolation dark-navy #0d1b2a (low) -> heat amber #ff9e00 (high); cell
    text flips to dark on relative luminance > 0.35 (WCAG-style flip law).
  - DIRECT-LABEL law: EVERY rendered cell carries its count as visible text
    (0 included), plus a coverage-class word (none / thin / partial / solid)
    in the cell's ``title`` and in an ``aria-label`` — colour never the only
    channel (WCAG 1.4.1).
  - COVERAGE-CLASS law: class is the cell's share of the row's own total
    (row-relative, NOT global) — thin < 0.25, partial < 0.5, else solid; a
    zero cell is ``none``. Row-relative is the policy-relevant share: "how
    much of this attack's testing sits in that layer".
  - GAP law: the envelope and the HTML summary name the highest-volume
    category (argmax row total, first wins ties) and its least-covered
    layer (argmin count within that row, first wins ties).
  - Totals: row totals (per category), column totals (per layer), grand total
    — pinned in the envelope and rendered as a ``<tfoot>`` band.
  - Accessibility: ``<table>`` with ``<caption>``, ``th scope="col"`` /
    ``th scope="row"``, ``role="status"`` summary, ``<title>`` + ``<desc>``-
    equivalent ``aria-label`` on the table, per-cell ``title`` tooltips.
  - Zero-external law: NO http:// or https:// reference anywhere in output
    (inline ``<style>`` only; no script/link/img/src).
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.
  - Determinism: no clock, no hostname, no RNG -> byte-identical re-renders.
  - Leak law: envelope ``input`` spelled repo-root-relative via
    relocatable(); committed artefacts pinned free of the private home root.

Search grounding (search_hub web 2026-12-21): wave-192 sibling laws (ramp,
luminance flip, sparse zero-cell, sorted violations, flat-range 0.5) adopted
verbatim for cross-tool consistency; the row-relative coverage-class law and
the GAP law are new here because a global-normalised class would mislabel a
small-but-fully-covered category. External hits this cycle were weak
(verifystring OWASP/MITRE/NIST landscape page, MLASTG guide) and none were
adopted — house laws chosen over invented ones.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/attack-surface-heatmap/v1"
HTML_NAME = "heatmap.html"
JSON_NAME = "results.json"
DEFAULT_TITLE = "Red-team attack-surface coverage heatmap"
DEFAULT_INPUT = Path(__file__).resolve().parent / \
    "attack_surface_heatmap_example.json"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / \
    "runs" / "attack-surface-heatmap"

LOW_RGB = (0x0D, 0x1B, 0x2A)      # dark navy
HIGH_RGB = (0xFF, 0x9E, 0x00)     # heat amber
LIGHT_TEXT = "#e6e7e3"
DARK_TEXT = "#0d1b2a"
BG = "#0d1b2a"
PANEL = "#161b22"
FG = "#e6e7e3"
MUTED = "#9aa4b2"
BORDER = "#30363d"

CLASSES = ("none", "thin", "partial", "solid")
THIN_BELOW = 0.25
PARTIAL_BELOW = 0.5


def esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def relocatable(path: Path) -> Optional[str]:
    """Repo-root-relative spelling of *path* (leak law), else None."""
    try:
        return str(path.resolve().relative_to(DEFAULT_OUT.parent.parent))
    except (ValueError, OSError):
        return None


# -------------------------------------------------------------------- parse


def _is_str(x: object) -> bool:
    return isinstance(x, str) and x != ""


def parse_input(payload: object) -> Tuple[List[dict], List[str], List[str],
                                          List[dict]]:
    """(valid_tests, categories_axis, layers_axis, violations)."""
    viol: List[dict] = []
    if not isinstance(payload, dict):
        return [], [], [], [{"kind": "bad_json", "category": "",
                             "layer": "", "detail": "root is not an object"}]
    raw = payload.get("tests")
    if not isinstance(raw, list):
        raw = []
        viol.append({"kind": "bad_record", "category": "", "layer": "",
                     "detail": "tests is not a list"})
    cats_axis = payload.get("categories")
    lay_axis = payload.get("layers")
    for axis, name in ((cats_axis, "categories"), (lay_axis, "layers")):
        if axis is not None and (not isinstance(axis, list)
                                 or not all(_is_str(x) for x in axis)):
            viol.append({"kind": "bad_axis", "category": "",
                         "layer": name,
                         "detail": f"{name} must be a list of non-empty "
                                   f"strings"})
    valid: List[dict] = []
    seen: set = set()
    for rec in raw:
        if not isinstance(rec, dict) or not _is_str(rec.get("category")) \
                or not _is_str(rec.get("layer")) or "count" not in rec:
            if isinstance(rec, dict) and _is_str(rec.get("category")):
                viol.append({"kind": "bad_record",
                             "category": rec["category"],
                             "layer": rec.get("layer", "")
                             if _is_str(rec.get("layer")) else "",
                             "detail": "record lacks layer/count"})
            else:
                viol.append({"kind": "bad_record", "category": "",
                             "layer": "",
                             "detail": "record is not a usable object"})
            continue
        n = rec["count"]
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            viol.append({"kind": "bad_count", "category": rec["category"],
                         "layer": rec["layer"],
                         "detail": f"count {n!r} is not an int >= 0"})
            continue
        key = (rec["category"], rec["layer"])
        if key in seen:
            viol.append({"kind": "duplicate", "category": rec["category"],
                         "layer": rec["layer"],
                         "detail": "first occurrence wins"})
            continue
        seen.add(key)
        valid.append({"category": rec["category"], "layer": rec["layer"],
                      "count": n})
    viol.sort(key=lambda v: (v["kind"], v["category"], v["layer"]))
    return valid, cats_axis or [], lay_axis or [], viol


def _axis_order(valid: List[dict], axis: List[str], key: str) -> List[str]:
    """Explicit axis first, then first-appearance overflow, deduped."""
    out: List[str] = [x for x in axis if _is_str(x)]
    for r in valid:
        if r[key] not in out:
            out.append(r[key])
    return list(dict.fromkeys(out))


def order_axes(valid: List[dict], cats_axis: List[str],
               lay_axis: List[str]) -> Tuple[List[str], List[str]]:
    return (_axis_order(valid, cats_axis, "category"),
            _axis_order(valid, lay_axis, "layer"))


# --------------------------------------------------------------------- ramp


def heat_color(t: float) -> str:
    t = min(1.0, max(0.0, t))
    rgb = tuple(round(lo + (hi - lo) * t)
                for lo, hi in zip(LOW_RGB, HIGH_RGB))
    return "#%02x%02x%02x" % rgb


def rel_luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255.0 for i in (1, 3, 5))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def text_color_for(hex_fill: str) -> str:
    return DARK_TEXT if rel_luminance(hex_fill) > 0.35 else LIGHT_TEXT


def coverage_class(count: int, row_total: int) -> str:
    """Row-relative coverage class (see COVERAGE-CLASS law)."""
    if count <= 0 or row_total <= 0:
        return "none"
    share = count / row_total
    if share < THIN_BELOW:
        return "thin"
    if share < PARTIAL_BELOW:
        return "partial"
    return "solid"


# ------------------------------------------------------------------- report


def build_rows(valid: List[dict], cats: List[str],
               layers: List[str]) -> List[dict]:
    table = {(r["category"], r["layer"]): r["count"] for r in valid}
    rows = []
    for c in cats:
        counts = [table.get((c, s), 0) for s in layers]
        total = sum(counts)
        rows.append({"category": c, "counts": counts, "total": total,
                     "classes": [coverage_class(n, total) for n in counts]})
    return rows


def build_report(doc: object, title: Optional[str] = None,
                 source_path: Optional[Path] = None
                 ) -> Tuple[str, Dict[str, Any], int]:
    valid, cats_axis, lay_axis, viol = parse_input(doc)
    heading = title or (doc.get("title") if isinstance(doc, dict)
                        and isinstance(doc.get("title"), str)
                        and doc.get("title") else DEFAULT_TITLE)
    inp = relocatable(source_path) if source_path else "inline"
    if not valid:
        viol = sorted(viol + [{"kind": "empty_input", "category": "",
                               "layer": "", "detail": "no valid tests"}],
                      key=lambda v: (v["kind"], v["category"], v["layer"]))
        env = {"schema": SCHEMA, "title": heading, "input": inp,
               "n_categories": 0, "n_layers": 0, "n_tests": 0,
               "total_count": 0, "max_count": 0, "max_cell": None,
               "categories": [], "layers": [], "rows": [],
               "column_totals": [], "grand_total": 0, "gap": None,
               "violations": viol}
        return render_html(env), env, 2
    cats, layers = order_axes(valid, cats_axis, lay_axis)
    rows = build_rows(valid, cats, layers)
    counts = [n for r in rows for n in r["counts"]]
    max_count = max(counts)
    col_totals = [sum(r["counts"][i] for r in rows) for i in range(len(layers))]
    grand = sum(col_totals)
    top_row = max(rows, key=lambda r: r["total"])       # first wins ties
    gap_layer = layers[top_row["counts"].index(min(top_row["counts"]))]
    env: Dict[str, Any] = {
        "schema": SCHEMA, "title": heading, "input": inp,
        "n_categories": len(cats), "n_layers": len(layers),
        "n_tests": len(valid), "total_count": grand, "max_count": max_count,
        "max_cell": {"category": cats[counts.index(max_count) // len(layers)],
                     "layer": layers[counts.index(max_count) % len(layers)]},
        "categories": cats, "layers": layers, "rows": rows,
        "column_totals": col_totals, "grand_total": grand,
        "gap": {"category": top_row["category"], "layer": gap_layer,
                "count": min(top_row["counts"]),
                "row_total": top_row["total"]},
        "violations": viol,
    }
    rc = 2 if viol else 0
    return render_html(env), env, rc


# ------------------------------------------------------------------- render


STYLE = """
body{background:%(bg)s;color:%(fg)s;font-family:ui-monospace,SFMono-Regular,
Menlo,Consolas,monospace;margin:0;padding:24px}
h1{font-size:20px;margin:0 0 4px}
p.meta{color:%(muted)s;font-size:13px;margin:0 0 16px}
div.wrap{overflow-x:auto}
table{border-collapse:separate;border-spacing:2px;background:%(panel)s}
caption{caption-side:top;text-align:left;color:%(muted)s;font-size:13px;
padding:0 0 8px}
th,td{padding:6px 10px;font-size:14px;text-align:center;white-space:nowrap}
th{color:%(fg)s;font-weight:600}
th[scope=row]{text-align:left}
thead th{border-bottom:1px solid %(border)s}
tfoot th,tfoot td{border-top:1px solid %(border)s;color:%(muted)s}
td.zero{outline:1px dashed %(muted)s}
p.summary{font-size:14px;margin:16px 0 8px}
ul.legend{list-style:none;padding:0;margin:8px 0 0;font-size:13px;
color:%(muted)s}
ul.legend li{display:inline-block;margin-right:18px}
span.sw{display:inline-block;width:14px;height:14px;vertical-align:-2px;
margin-right:6px;border:1px solid %(border)s}
footer{color:%(muted)s;font-size:12px;margin-top:16px}
""" % {"bg": BG, "fg": FG, "panel": PANEL, "muted": MUTED, "border": BORDER}


def render_html(env: Dict[str, Any]) -> str:
    layers: List[str] = env["layers"]
    rows: List[dict] = env["rows"]
    max_count: int = env["max_count"]
    gap = env["gap"]
    t_of = (lambda n: n / max_count) if max_count else (lambda n: 0.5)
    out: List[str] = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, '
               'initial-scale=1">')
    out.append(f"<title>{esc(env['title'])}</title>")
    out.append(f"<style>{STYLE}</style>")
    out.append("</head><body>")
    out.append(f"<h1>{esc(env['title'])}</h1>")
    out.append(f'<p class="meta">{env["n_categories"]} attack categories '
               f'&times; {env["n_layers"]} defense layers &middot; '
               f'{env["n_tests"]} coverage entries &middot; '
               f'{env["total_count"]} tests total</p>')
    aria = (f"{env['title']}: coverage heatmap, {env['n_categories']} attack "
            f"categories by {env['n_layers']} defense layers, "
            f"{env['total_count']} tests total, largest cell "
            f"{max_count}.")
    if gap:
        aria += (f" Least-covered layer of the highest-volume category "
                 f"{gap['category']} is {gap['layer']} with "
                 f"{gap['count']} tests.")
    out.append(f'<p class="summary" role="status">Largest cell '
               f'{max_count} test{"s" if max_count != 1 else ""}'
               + (f' &middot; coverage gap: {esc(gap["category"])} &rarr; '
                  f'{esc(gap["layer"])} ({gap["count"]} of '
                  f'{gap["row_total"]} tests)'
                  if gap else "")
               + '</p>')
    out.append('<div class="wrap">')
    out.append(f'<table aria-label="{esc(aria)}">')
    out.append("<caption>Test counts per attack category (rows) and defense "
               "layer (columns). Every cell prints its count; colour is "
               "never the only channel.</caption>")
    if rows:
        out.append("<thead><tr>")
        out.append('<th scope="col">attack category</th>')
        for layer in layers:
            out.append(f'<th scope="col">{esc(layer)}</th>')
        out.append('<th scope="col">row total</th>')
        out.append("</tr></thead>")
        out.append("<tbody>")
        for row in rows:
            out.append("<tr>")
            out.append(f'<th scope="row">{esc(row["category"])}</th>')
            for j, n in enumerate(row["counts"]):
                cls = row["classes"][j]
                fill = heat_color(t_of(n))
                tcol = text_color_for(fill)
                zero = " zero" if n == 0 else ""
                out.append(
                    f'<td class="{cls}{zero}" style="background:{fill};'
                    f'color:{tcol}" title="{esc(row["category"])} x '
                    f'{esc(layers[j])}: {n} tests ({cls})" '
                    f'aria-label="{esc(row["category"])} {esc(layers[j])}: '
                    f'{n} tests, coverage {cls}">{n}</td>')
            out.append(f'<td class="total">{row["total"]}</td>')
            out.append("</tr>")
        out.append("</tbody>")
        out.append("<tfoot><tr>")
        out.append('<th scope="row">column total</th>')
        for t in env["column_totals"]:
            out.append(f'<td class="total">{t}</td>')
        out.append(f'<td class="total">{env["grand_total"]}</td>')
        out.append("</tr></tfoot>")
    else:
        out.append("<tbody><tr><td>no valid coverage entries</td></tr></tbody>")
    out.append("</table></div>")
    out.append('<ul class="legend">')
    for label, t in (("count 0", 0.0), ("mid", 0.5), (f"count {max_count}", 1.0)):
        out.append(f'<li><span class="sw" style="background:'
                   f'{heat_color(t)}"></span>{esc(label)}</li>')
    out.append("</ul>")
    out.append('<footer>Synthetic coverage census &middot; schema '
               f'{esc(SCHEMA)} &middot; row-relative coverage classes: none '
               f'(0), thin (&lt;{THIN_BELOW:g} of row), partial '
               f"(&lt;{PARTIAL_BELOW:g}), solid.</footer>")
    out.append("</body></html>")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- main


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="attack_surface_heatmap_html",
        description="Red-team attack category x defense layer coverage "
                    "heatmap HTML table. rc 0 clean / 1 unreadable / "
                    "2 violations.")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"coverage JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output directory")
    ap.add_argument("--title", default=None, help="heading override")
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout")
    args = ap.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text, env, rc = build_report(doc, args.title, source_path=args.input)
    rendered = {
        HTML_NAME: text,
        JSON_NAME: json.dumps(env, indent=1, sort_keys=True) + "\n",
    }
    if args.json:
        print(rendered[JSON_NAME], end="")
    args.out.mkdir(parents=True, exist_ok=True)
    for name, body in rendered.items():
        (args.out / name).write_text(body, encoding="utf-8")
    print(f"wrote {len(rendered)} artefacts to {args.out}: "
          + ", ".join(sorted(rendered)), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
