#!/usr/bin/env python3
"""Wave 187 — eval failure-taxonomy treemap SVG generator CLI.

Pure-Python stdlib, offline, deterministic. Converts synthetic
failure-category counts into an accessible dark-theme proportional
SVG treemap (slice-and-dice layout, cf. d3-hierarchy treemap: area is
proportional to value) plus a JSON envelope.

Input: JSON object {"categories": [{"name": str, "count": number}]}
(a bare top-level list of category objects is also accepted).

Ordering law (deterministic):
  - categories sorted by count DESC, name ASC tie-break (biggest
    failure first, the treemap/pareto convention).

Proportional-area law (slice layout):
  - plot width is split at cumulative-proportion boundaries:
    x_i = round(ML + (prefix_i / total) * PW); cell i spans
    [x_{i-1}, x_i). Widths are boundary differences, so the last cell
    absorbs rounding and the cells tile the plot exactly (no gaps, no
    overlap, sum(widths) == PW).
  - pct = count / total * 100, displayed "%.1f"; zero-count categories
    keep a zero-width cell (boundary-diff law) but stay in the legend
    and envelope with count 0 and pct 0.0.

Violations (deterministic (kind, name) sort):
  bad_json (top level not an object/list, or categories missing or not
  a list; name = "root"), bad_category (name missing/not a string/
  empty, or count missing, non-numeric, bool, or negative; name = the
  category name when a string else str(index)), empty_input.

SVG laws:
  - zero-external: no href/src/http references outside the xmlns; no
    <script>.
  - role="img" + aria-labelledby; <title> and <desc> are the first two
    children; desc states n, total, and the top category with its pct
    in words (never colour alone).
  - in-cell labels (name, count, pct) when the cell is wide enough
    (>= 90 px); every category appears in the legend with swatch,
    name, count and pct regardless of width.
  - integer crisp geometry (round()); deterministic: no timestamps,
    no hashes; input order only via the ordering law.

Envelope: schema l3-portfolio/failure-taxonomy-treemap/v1 with title,
summary (n_categories/total/top_name/top_pct), categories_detail rows
(name/count/pct/x_px/width_px), violations.
CLI rc: 0 clean, 2 violations, 1 main failure (missing file, write
failure).

Usage:
  python3 failure_taxonomy_treemap_svg.py cats.json --out tm.svg
  python3 failure_taxonomy_treemap_svg.py cats.json --json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "failure-taxonomy-treemap"
SCHEMA = "l3-portfolio/failure-taxonomy-treemap/v1"

BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
PALETTE = ("#5b9dff", "#34d399", "#f0a35c", "#c084fc", "#f472b6",
           "#38bdf8", "#a3e635", "#fb923c", "#e879f9", "#4ade80")

W = 880
ML, MR, MT, MB = 40, 40, 70, 120
PH = 260  # plot height
PW = W - ML - MR
MIN_LABEL_PX = 90  # in-cell label law threshold


def _num(v: object) -> float | None:
    """Finite non-negative number or None (bool rejected)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    if math.isnan(f) or math.isinf(f) or f < 0.0:
        return None
    return f


def parse_input(doc: object) -> tuple[list[dict], list[dict]]:
    """(good categories, violations). Accepts {categories:[...]} or a
    bare list. bad_category name = category name when a string, else
    str(index)."""
    viol: list[dict] = []
    if isinstance(doc, dict):
        cats = doc.get("categories")
        if not isinstance(cats, list):
            viol.append({"kind": "bad_json", "name": "root",
                         "detail": "categories missing or not a list"})
            return [], _sorted(viol)
    elif isinstance(doc, list):
        cats = doc
    else:
        viol.append({"kind": "bad_json", "name": "root",
                     "detail": "top level is not an object or list"})
        return [], _sorted(viol)
    good: list[dict] = []
    for i, c in enumerate(cats):
        if not isinstance(c, dict):
            viol.append({"kind": "bad_category", "name": str(i),
                         "detail": "category is not an object"})
            continue
        name = c.get("name")
        cname = name if isinstance(name, str) and name.strip() else str(i)
        if not isinstance(name, str) or not name.strip():
            viol.append({"kind": "bad_category", "name": cname,
                         "detail": "name missing or not a string"})
            continue
        count = _num(c.get("count"))
        if count is None:
            viol.append({"kind": "bad_category", "name": cname,
                         "detail": "count missing, non-numeric, bool, "
                                   "or negative"})
            continue
        good.append({"name": name, "count": count})
    good.sort(key=lambda c: (-c["count"], c["name"]))
    if not good and not viol:
        viol.append({"kind": "empty_input", "name": "",
                     "detail": "no categories in input"})
    return good, _sorted(viol)


def _sorted(viol: list[dict]) -> list[dict]:
    viol.sort(key=lambda v: (v["kind"], v["name"]))
    return viol


def layout(cats: list[dict]) -> tuple[list[dict], float]:
    """Boundary-diff slice layout: x_i/width_px rows + total."""
    total = sum(c["count"] for c in cats)
    rows: list[dict] = []
    if total <= 0.0:
        # all-zero counts: every category zero-width, pct 0.0
        for c in cats:
            rows.append({"name": c["name"], "count": c["count"],
                         "pct": 0.0, "x_px": ML, "width_px": 0})
        return rows, total
    prefix = 0.0
    prev_x = ML
    for c in cats:
        prefix += c["count"]
        x = round(ML + (prefix / total) * PW)
        rows.append({"name": c["name"], "count": c["count"],
                     "pct": c["count"] / total * 100.0,
                     "x_px": prev_x, "width_px": x - prev_x})
        prev_x = x
    return rows, total


def build_report(doc: object, title: str) -> tuple[str, list[dict],
                                                        dict, int]:
    """(svg_text, violations, envelope, rc). rc 0 clean, 2 violations."""
    cats, viol = parse_input(doc)
    rows, total = layout(cats)
    top = rows[0] if rows else None
    summary = {
        "n_categories": len(rows),
        "total": total,
        "top_name": top["name"] if top else None,
        "top_pct": top["pct"] if top else None,
    }
    env = {"schema": SCHEMA, "title": title, "summary": summary,
           "categories_detail": rows, "violations": viol}
    svg = render_svg(env, rows)
    rc = 2 if viol else 0
    return svg, viol, env, rc


# ------------------------------------------------------------------ SVG


def _esc(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _pct(v: float) -> str:
    return f"{v:.1f}"


def render_svg(env: dict, rows: list[dict]) -> str:
    title = _esc(env["title"])
    s: dict = env["summary"]
    total = s["total"]
    # height law: legend block scales with category count
    h = MT + PH + 44 + max(len(rows), 1) * 18
    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
        f'height="{h}" viewBox="0 0 {W} {h}" '
        f'role="img" aria-labelledby="tm-title tm-desc">',
        f'<title id="tm-title">{title}</title>',
        '<desc id="tm-desc">Treemap of eval failure categories: cell '
        'area is proportional to the failure count. '
        f'{s["n_categories"]} categories, total {round(total)} failures'
        + (f'. Largest category {_esc(s["top_name"])} with '
            f'{_pct(s["top_pct"])} percent.' if s["top_name"] else '.')
        + '</desc>',
        f'<rect width="{W}" height="{h}" fill="{BG}"/>',
    ]
    out.append(f'<text x="{ML}" y="30" fill="{TEXT}" font-size="16" '
               f'font-weight="bold">{title}</text>')
    out.append(f'<text x="{ML}" y="50" fill="{MUTED}" font-size="12">'
               f'{s["n_categories"]} categories · total '
               f'{round(total)} failures · cell area proportional to '
               f'count</text>')
    # plot panel
    out.append(f'<rect x="{ML}" y="{MT}" width="{PW}" height="{PH}" '
               f'fill="{PANEL}" stroke="{GRID}"/>')
    # cells (slice layout; zero-width cells invisible but legal)
    for i, r in enumerate(rows):
        if r["width_px"] <= 0:
            continue
        color = PALETTE[i % len(PALETTE)]
        tip = (f'{r["name"]}: {round(r["count"])} failures '
               f'({_pct(r["pct"])}%)')
        out.append(
            f'<rect x="{r["x_px"]}" y="{MT}" width="{r["width_px"]}" '
            f'height="{PH}" fill="{color}" stroke="{BG}" '
            f'stroke-width="1"><title>{_esc(tip)}</title></rect>')
        if r["width_px"] >= MIN_LABEL_PX:
            cx = r["x_px"] + r["width_px"] // 2
            out.append(f'<text x="{cx}" y="{MT + PH // 2 - 8}" '
                       f'fill="{BG}" font-size="12" font-weight="bold" '
                       f'text-anchor="middle">{_esc(r["name"])}</text>')
            out.append(f'<text x="{cx}" y="{MT + PH // 2 + 10}" '
                       f'fill="{BG}" font-size="12" text-anchor='
                       f'"middle">{round(r["count"])} '
                       f'({_pct(r["pct"])}%)</text>')
    # legend: every category, swatch + name + count + pct
    ly = MT + PH + 28
    for i, r in enumerate(rows):
        color = PALETTE[i % len(PALETTE)]
        out.append(f'<rect x="{ML}" y="{ly - 9}" width="10" height="10" '
                   f'fill="{color}" rx="2"/>')
        out.append(f'<text x="{ML + 14}" y="{ly}" fill="{TEXT}" '
                   f'font-size="12">{_esc(r["name"])} — '
                   f'{round(r["count"])} ({_pct(r["pct"])}%)</text>')
        ly += 18
    # in-SVG summary line (never colour alone)
    out.append(f'<text x="{ML}" y="{ly + 6}" fill="{MUTED}" '
               f'font-size="11">slice-and-dice treemap: cell boundaries '
               f'at cumulative proportions; widths tile the plot '
               f'exactly (last cell absorbs rounding)</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", nargs="?", type=Path, default=None,
                    help='JSON {"categories": [{name, count}]} or list')
    ap.add_argument("--out", type=Path,
                    default=RUN_DIR / "failure_taxonomy_treemap.svg")
    ap.add_argument("--summary-out", type=Path, default=None,
                    help="envelope JSON path (default: next to --out)")
    ap.add_argument("--title", default="Eval failure taxonomy")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON to stdout")
    args = ap.parse_args(argv)
    if args.input is None:
        print("error: input JSON required", file=sys.stderr)
        return 1
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError:
        print("error: input is not valid JSON", file=sys.stderr)
        return 1
    svg, viol, env, rc = build_report(doc, args.title)
    summary_out = args.summary_out or args.out.with_suffix(".json")
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(svg, encoding="utf-8")
        summary_out.write_text(json.dumps(env, indent=2) + "\n",
                               encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(env, indent=2))
    if rc == 2:
        kinds = sorted({v["kind"] for v in viol})
        print(f"violations: {len(viol)} ({', '.join(kinds)})",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
