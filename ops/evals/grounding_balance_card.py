#!/usr/bin/env python3
"""grounding_balance_card.py — grounding-benchmark dataset balance card CLI (CSV -> HTML).

Pure stdlib. Reads a synthetic grounding-benchmark CSV with columns

    app_category,element_type,samples

and renders a printable single-file dark-theme HTML summary (zero external
CDN -- the strict law is that the literal substring ``http`` never appears):

* a totals strip (samples, categories, element types, cells, coverage %);
* one card per app category (document order) with its total, share %, and a
  per-element-type row whose proportional bar chip carries an aria-label
  (color is never the sole carrier);
* an element-type census table (samples, share %, balance ratio max/min,
  worst-sampled category) with scoped headers, so the summary survives
  without the cards.

Deterministic: same input -> byte-identical HTML; the envelope reports
html_sha256.

LAWS:
- ORDER LAW: categories and element types in first-appearance (document)
  order; no sorting anywhere.
- SHARE LAW: share_pct = round(count / total * 100, 1) for type shares and
  category shares; card chip width = round(count / card_max * 100, 1)
  (card_max = the category's largest cell; 0 when card_max == 0).
- BALANCE LAW: per element type balance_ratio = max/min over the cells of
  that type, rounded 2 decimals; min == 0 -> null (rendered ``n/a``);
  worst_category = the category with the smallest cell count (ties -> first
  appearance). overall_imbalance = max of the non-null RAW ratios, rounded
  2 decimals; null when no type has a ratio.
- COVERAGE LAW: cells = CSV row count; matrix = categories x element_types;
  coverage_pct = round(cells / matrix * 100, 1).
- CSV LAW: exact header, 3 fields, samples a non-negative int, unique
  (app_category, element_type) pairs, non-empty category and type
  (codes ``bad_header`` / ``empty`` / ``bad_field_count_line_N`` /
  ``bad_row_line_N`` / ``dup_row_line_N`` / ``bad_number_line_N``, line
  numbers 1-based with the header as line 1 -> rc 3 ``gbc:`` prefix).
- ZERO-HTTP LAW: literal ``http`` never appears in the HTML.
- DETERMINISM LAW: byte-identical HTML; ``html_sha256`` in the envelope.

CLI:

    python3 grounding_balance_card.py bench.csv \
        [--title TITLE] [--out FILE] [--json] [--quiet]

Exit codes: 0 success, 3 validation failure (messages prefixed ``gbc:``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/grounding-balance-card/v1"
HEADER = "app_category,element_type,samples"
DEFAULT_TITLE = "Grounding benchmark dataset balance card"

CHIP_COLORS = ("#58a6ff", "#3fb96a", "#d29922", "#bc8cff", "#f778ba", "#2ea5a5")


def _fail(code: str) -> None:
    print(f"gbc: {code}", file=sys.stderr)
    raise SystemExit(3)


def parse(text: str) -> list[dict]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != HEADER:
        _fail("bad_header")
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for i, raw in enumerate(lines[1:], start=2):
        if not raw.strip():
            _fail("empty")
        fields = [f.strip() for f in raw.split(",")]
        if len(fields) != 3:
            _fail(f"bad_field_count_line_{i}")
        category, element, value = fields
        if not category or not element:
            _fail(f"bad_row_line_{i}")
        key = (category, element)
        if key in seen:
            _fail(f"dup_row_line_{i}")
        seen.add(key)
        if not value.isdigit():
            _fail(f"bad_number_line_{i}")
        rows.append(
            {"app_category": category, "element_type": element,
             "samples": int(value)}
        )
    if not rows:
        _fail("empty")
    return rows


def build(rows: list[dict], title: str) -> dict:
    # ORDER LAW: first-appearance order for both axes.
    categories: list[str] = []
    types: list[str] = []
    cells: dict[str, dict[str, int]] = {}
    for row in rows:
        cat, elem, n = row["app_category"], row["element_type"], row["samples"]
        if cat not in cells:
            cells[cat] = {}
            categories.append(cat)
        if elem not in types:
            types.append(elem)
        cells[cat][elem] = n
    total = sum(r["samples"] for r in rows)

    per_category = []
    for cat in categories:
        cat_total = sum(cells[cat].values())
        per_category.append(
            {
                "app_category": cat,
                "total": cat_total,
                "share_pct": _share(cat_total, total),
                "cells": {t: cells[cat][t] for t in types if t in cells[cat]},
            }
        )

    per_type = []
    raw_ratios: list[float] = []
    for elem in types:
        samples = sum(cells[cat].get(elem, 0) for cat in categories
                      if elem in cells[cat])
        readings = [(cat, cells[cat][elem]) for cat in categories
                    if elem in cells[cat]]
        lo_cat, lo = min(readings, key=lambda cr: (cr[1], categories.index(cr[0])))
        hi = max(n for _, n in readings)
        ratio = None
        if lo > 0:
            ratio = round(hi / lo, 2)
            raw_ratios.append(hi / lo)
        per_type.append(
            {
                "element_type": elem,
                "samples": samples,
                "share_pct": _share(samples, total),
                "balance_ratio": ratio,
                "worst_category": lo_cat,
            }
        )

    matrix = len(categories) * len(types)
    coverage = _share(len(rows), matrix) if matrix else 0.0
    overall = round(max(raw_ratios), 2) if raw_ratios else None
    return {
        "schema": SCHEMA,
        "title": title,
        "totals": {
            "samples": total,
            "categories": len(categories),
            "element_types": len(types),
            "cells": len(rows),
            "coverage_pct": coverage,
        },
        "per_category": per_category,
        "per_type": per_type,
        "overall_imbalance": overall,
    }


def _share(part: int, whole: int) -> float:
    return round(part / whole * 100, 1) if whole else 0.0


def _fmt_ratio(ratio) -> str:
    return "n/a" if ratio is None else f"{ratio:.2f}"


def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def render(env: dict) -> str:
    t = env["totals"]
    lines = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{_esc(env['title'])}</title>",
        "<style>",
        "body{background:#0d1117;color:#e6edf3;font-family:system-ui,sans-serif;"
        "margin:24px;max-width:960px}",
        "h1{font-size:22px}h2{font-size:17px;margin-top:28px}",
        ".totals{color:#8b949e;font-size:13px}",
        ".card{background:#161b22;border:1px solid #30363d;border-radius:8px;"
        "padding:12px 16px;margin:12px 0}",
        ".card h3{margin:0 0 8px;font-size:15px}",
        ".row{display:flex;align-items:center;gap:8px;margin:4px 0;font-size:13px}",
        ".row .name{width:120px}",
        ".row .num{width:110px;color:#8b949e}",
        ".chip{height:12px;border-radius:3px;min-width:2px}",
        "table{border-collapse:collapse;font-size:13px;margin-top:8px}",
        "th,td{border:1px solid #30363d;padding:4px 10px;text-align:left}",
        "th{background:#161b22}",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{_esc(env['title'])}</h1>",
        f'<p class="totals">samples: {t["samples"]} · categories: '
        f'{t["categories"]} · element types: {t["element_types"]} · cells: '
        f'{t["cells"]} · coverage: {t["coverage_pct"]}% · overall imbalance: '
        f'{_fmt_ratio(env["overall_imbalance"])}</p>',
        "<h2>App-category cards</h2>",
    ]
    for card in env["per_category"]:
        cat = card["app_category"]
        lines.append(
            f'<section class="card"><h3>{_esc(cat)} — {card["total"]} samples '
            f'({card["share_pct"]}% of corpus)</h3>'
        )
        card_max = max(card["cells"].values())
        for j, (elem, n) in enumerate(card["cells"].items()):
            color = CHIP_COLORS[j % len(CHIP_COLORS)]
            width = round(n / card_max * 100, 1) if card_max else 0.0
            lines.append(
                f'<div class="row"><span class="name">{_esc(elem)}</span>'
                f'<span class="num">{n} samples</span>'
                f'<span class="chip" style="width:{width}%;background:{color}" '
                f'role="img" aria-label="{_esc(elem)} {n} samples in {_esc(cat)}, '
                f'{width}% of the largest cell"></span></div>'
            )
        lines.append("</section>")
    lines.extend(
        [
            "<h2>Element-type census</h2>",
            "<table>",
            "<thead><tr><th scope=\"col\">element type</th>"
            "<th scope=\"col\">samples</th><th scope=\"col\">share %</th>"
            "<th scope=\"col\">balance ratio (max/min)</th>"
            "<th scope=\"col\">worst category</th></tr></thead>",
            "<tbody>",
        ]
    )
    for r in env["per_type"]:
        lines.append(
            f'<tr><th scope="row">{_esc(r["element_type"])}</th>'
            f"<td>{r['samples']}</td><td>{r['share_pct']}</td>"
            f"<td>{_fmt_ratio(r['balance_ratio'])}</td>"
            f"<td>{_esc(r['worst_category'])}</td></tr>"
        )
    lines.extend(["</tbody>", "</table>", "</body>", "</html>", ""])
    return "\n".join(lines)


def run(text: str, title: str = DEFAULT_TITLE):
    rows = parse(text)
    env = build(rows, title)
    html = render(env)
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return env, html


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV input (app_category,element_type,samples)")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the HTML summary to this path")
    ap.add_argument("--json", action="store_true", help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout HTML")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"gbc: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, html = run(text, args.title)
    except SystemExit as exc:  # _fail already printed the code
        return int(exc.code)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(html, end="")
    if args.out and not args.quiet:
        print(
            f"gbc: wrote {args.out} (sha256 {env['html_sha256'][:12]})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
