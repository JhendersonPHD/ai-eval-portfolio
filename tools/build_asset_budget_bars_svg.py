#!/usr/bin/env python3
"""build_asset_budget_bars_svg.py — static asset byte-budget bars (CSV -> HTML).

Wave 331. Pure stdlib (``csv``, ``re``, ``html``, ``argparse``, ``json``,
``math``, ``os``, ``sys``): a synthetic per-page asset byte-budget CSV ->
ONE **accessible inline-SVG horizontal bar chart** in a single-file
obsidian-dark HTML document. Zero external CDN, zero JavaScript. The
lane's first *budget-threshold* chart: every row is a bar against a
dashed BUDGET TICK, coloured pass (within) / warn (over), with a TEXT
verdict badge (never colour-alone) — the accessibility pattern the
``svg-animation.com`` title/desc/ARIA guide and WCAG 2.2 chart guidance
pin for this lane.

Input CSV (UTF-8, ``utf-8-sig``; BOM tolerated; first row = header)::

    page,asset_type,bytes[,budget_bytes]
    home,html,48210,200000
    home,image,312400,250000

``budget_bytes`` is OPTIONAL: when the column is absent the ``--budget``
override (default 200000) applies to every row.

FOURTEEN laws
-------------
1.  CSV_HEADER — the header must contain exactly the required set
    ``{page, asset_type, bytes}`` (order-insensitive, case-insensitive,
    whitespace-stripped) plus the OPTIONAL ``budget_bytes``; a missing
    required column or a duplicate header cell -> rc 2 (``bad_header``).
2.  ROW_COUNT — 1..60 data rows; more -> rc 2 (``row_count``). A
    header-only CSV is VALID: an empty chart, rc 0 (the
    csv_pareto_scatter precedent).
3.  PAGE — non-empty string after strip; else ``row[N].bad_page``.
4.  ASSET_TYPE — ``^[a-z0-9+-]{1,24}$`` after strip+lower; else
    ``row[N].bad_asset_type`` (the bad row still renders with the raw
    lowercased label).
5.  BYTES — plain finite float >= 0 (bool rejected; inf/nan rejected);
    else ``row[N].bad_bytes`` (the row renders at width 0).
6.  BUDGET — per-row ``budget_bytes`` when the column exists, else the
    ``--budget`` override (default 200000); a <=0/non-finite override ->
    rc 2 (``bad_budget``); a bad per-row cell -> ``row[N].bad_budget``
    (falls back to the override for that row's tick).
7.  VERDICT — ``bytes > budget`` -> OVER (warn), else WITHIN (pass);
    boundary law: ``bytes == budget`` is WITHIN (strict >). The badge is
    TEXT, never colour-alone.
8.  ORDER — bars in CSV document order; never sorted.
9.  SCALE — global normalisation: ``denom = max(all bytes, all budgets,
    1)`` so EVERY budget tick is inside the plot; width =
    ``bytes/denom*BAR_W`` rounded to 0.1 px; ``bytes == 0`` -> width 0.
10. A11Y — the svg carries ``role="img"`` + ``aria-labelledby`` pointing
    at its ``<title>``/``<desc>`` ids; every bar row is a ``<g>`` with a
    per-row ``<title>`` tooltip carrying the numbers and the verdict.
11. ESCAPE — ``html.escape(quote=True)`` on every text node and attribute
    value (HTML and SVG alike); raw markup never passed through.
12. NO-CDN / NO-JS — no ``<script`` / ``<link`` / ``@import`` /
    ``url(http`` / ``src=`` / ``href=`` (internal anchors aside) on the
    page; the chart is one inline ``<svg>``.
13. RC — 0 clean (or valid-empty) / 1 findings / 2 structural
    (``file_unreadable``, ``bad_header``, ``row_count``, ``bad_budget``,
    ``bad_title``).
14. DETERMINISM — no clock, no randomness: two renders are byte-identical.

Print law: ``@media print`` + ``print-color-adjust: exact`` (the dark
theme survives paper), pinned like w289/w330.

CLI
---
::

    build_asset_budget_bars_svg.py BUDGETS.csv [--budget N] [--title T]
        [--out FILE] [--format html|json|both] [--report]

``--out`` writes the SAME bytes as stdout (byte parity pinned);
``--format json`` prints the state envelope; ``--format both`` prints
HTML then the JSON; ``--report`` prints the envelope to stderr.
"""

from __future__ import annotations

import argparse
import csv
import html as html_mod
import io
import json
import math
import os
import re
import sys

GENERATOR = "build_asset_budget_bars_svg"
REQUIRED_COLS = ("page", "asset_type", "bytes")
OPTIONAL_COL = "budget_bytes"
ASSET_TYPE_RE = re.compile(r"^[a-z0-9+-]{1,24}$")
DEFAULT_BUDGET = 200000.0
MAX_ROWS = 60

# House palette — identical constants to case_study_metric_bars_svg.py
# (w289), build_case_study_md_html.py (w329) and the filter index (w330).
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"

# Geometry (pinned): one row per CSV row, document order.
SVG_W = 860
LABEL_W = 230
RIGHT_W = 150
BAR_W = SVG_W - LABEL_W - RIGHT_W  # 480
ROW_H = 34
ROW_GAP = 6
TOP = 12

STYLE = (
    ":root{--bg:%(bg)s;--card:%(card)s;--line:%(line)s;--text:%(text)s;"
    "--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;"
    "--pass:%(pass)s;--warn:%(warn)s;}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font:16px/1.6 system-ui,-apple-system,'Segoe UI',sans-serif;}"
    "main{max-width:920px;margin:0 auto;padding:32px 24px 64px;}"
    "h1{color:var(--obsidian);font-size:1.7rem;border-bottom:2px solid "
    "var(--line);padding-bottom:0.3em;}"
    ".ab-sub{color:var(--muted);margin:0 0 1.2em;}"
    ".ab-fig{background:var(--card);border:1px solid var(--line);"
    "border-radius:10px;padding:14px;margin:0 0 1.5em;}"
    ".ab-fig svg{width:100%%;height:auto;display:block;}"
    ".ab-lbl{fill:var(--text);font:12px system-ui,sans-serif;}"
    ".ab-val{fill:var(--muted);font:11px ui-monospace,monospace;}"
    ".ab-over{fill:var(--warn);font:bold 11px ui-monospace,monospace;}"
    ".ab-within{fill:var(--pass);font:bold 11px ui-monospace,monospace;}"
    ".ab-tick{stroke:var(--obsidian);stroke-width:1.5;stroke-dasharray:4 3;}"
    ".ab-pass{fill:var(--pass);}.ab-warn{fill:var(--warn);}"
    ".ab-baseline{stroke:var(--line);stroke-width:1;}"
    ".ab-empty{fill:var(--dim);font:13px system-ui,sans-serif;}"
    ".ab-findings{background:var(--card);border:1px solid var(--warn);"
    "border-radius:8px;padding:12px 16px;margin-top:1.5em;}"
    ".ab-findings h2{color:var(--warn);font-size:1.05rem;margin:0 0 0.5em;}"
    ".ab-findings ul{margin:0;}"
    "@media print{body{background:#fff;color:#111;"
    "print-color-adjust:exact;-webkit-print-color-adjust:exact;}"
    "h1{color:#111;}.ab-fig{border:1px solid #ccc;background:#fff;}"
    ".ab-lbl{fill:#111;}.ab-val{fill:#333;}}"
    "@page{margin:18mm 16mm;}"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
    "pass": C_PASS, "warn": C_WARN,
}


def _fmt(n: float) -> str:
    """Byte formatting: integral -> int, else %g (deterministic)."""
    if math.isfinite(n) and n == int(n):
        return str(int(n))
    return "%g" % n


def _num(text: str):
    """Plain float or None (bool-safe, inf/nan rejected by caller)."""
    try:
        v = float(text)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    return v


# ------------------------------------------------------------ validation


def parse_header(header: list) -> dict:
    """Law 1. Returns {col: index} or raises KeyError with a reason."""
    norm = [h.strip().lower() for h in header]
    idx: dict = {}
    for i, h in enumerate(norm):
        if h in idx:
            raise ValueError("bad_header:duplicate")
        idx[h] = i
    for col in REQUIRED_COLS:
        if col not in idx:
            raise ValueError("bad_header:missing:%s" % col)
    return idx


def validate(text: str, source: str, budget_override: float,
             title: str) -> dict:
    """Laws 2-8 + 13. Returns the state dict (never raises)."""
    findings: list = []
    state: dict = {
        "source": source,
        "rc": 0,
        "title": title,
        "budget_default": budget_override,
        "counts": {"rows": 0, "over": 0, "total_bytes": 0},
        "findings": findings,
        "rows": [],
    }
    rdr = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    try:
        header = next(rdr)
    except StopIteration:
        state["rc"] = 2
        findings.append("bad_header:empty")
        return state
    try:
        idx = parse_header(header)
    except ValueError as exc:
        state["rc"] = 2
        findings.append(str(exc))
        return state

    has_budget_col = OPTIONAL_COL in idx
    rows: list = []
    seen: set = set()
    for data_i, raw in enumerate(rdr):
        if not raw or all(not c.strip() for c in raw):
            continue  # blank lines skipped, not numbered
        n = data_i + 1  # 1-based DATA row number
        if len(rows) >= MAX_ROWS:
            state["rc"] = 2
            findings.append("row_count")
            return state
        where = "row[%d]" % n
        get = lambda col: (raw[idx[col]].strip()
                           if idx[col] < len(raw) else "")
        page = get("page")
        if not page:
            findings.append(where + ".bad_page")
        atype_raw = get("asset_type").lower()
        if not ASSET_TYPE_RE.match(atype_raw):
            findings.append(where + ".bad_asset_type")
        key = (page, atype_raw)
        if key in seen:
            findings.append(where + ".duplicate_row")
        seen.add(key)

        bytes_v = _num(get("bytes"))
        if bytes_v is None or bytes_v < 0:
            findings.append(where + ".bad_bytes")
            bytes_v = 0.0
        budget_v = budget_override
        if has_budget_col:
            cell = get(OPTIONAL_COL)
            if cell:
                bv = _num(cell)
                if bv is None or bv <= 0:
                    findings.append(where + ".bad_budget")
                else:
                    budget_v = bv
            else:
                findings.append(where + ".bad_budget")
        over = bytes_v > budget_v
        rows.append({
            "page": page, "asset_type": atype_raw, "bytes": bytes_v,
            "budget": budget_v, "over": over,
            "verdict": "OVER" if over else "WITHIN",
        })

    state["rows"] = rows
    state["counts"] = {
        "rows": len(rows),
        "over": sum(1 for r in rows if r["over"]),
        "total_bytes": sum(r["bytes"] for r in rows),
    }
    if findings:
        state["rc"] = 1
    return state


# ------------------------------------------------------------- rendering


def _denom(state: dict) -> float:
    """Law 9: max(all bytes, all budgets, 1) so every tick is inside."""
    vals = [r["bytes"] for r in state["rows"]]
    vals += [r["budget"] for r in state["rows"]]
    return max(vals + [1.0])


def render(state: dict) -> str:
    """The full single-file HTML page with the inline SVG (laws 7-12)."""
    esc = html_mod.escape
    rows = state["rows"]
    denom = _denom(state)
    c = state["counts"]
    parts: list = []
    parts.append("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n")
    parts.append("<meta charset=\"utf-8\">\n")
    parts.append(f"<title>{esc(state['title'], quote=True)}</title>\n")
    parts.append(
        f"<meta name=\"generator\" content=\"{GENERATOR}\">\n")
    parts.append(
        f"<meta name=\"source\" content=\"{esc(state['source'], quote=True)}\">\n")
    parts.append(f"<style>\n{STYLE}\n</style>\n</head>\n<body>\n<main>\n")
    parts.append(f"<h1>{esc(state['title'])}</h1>\n")
    parts.append(
        f"<p class=\"ab-sub\">{c['rows']} asset rows &middot; "
        f"{c['over']} over budget &middot; {_fmt(c['total_bytes'])} B "
        f"total &middot; budget tick = obsidian dashed line</p>\n")

    height = TOP + max(len(rows), 1) * (ROW_H + ROW_GAP) + 10
    parts.append("<figure class=\"ab-fig\">\n")
    parts.append(
        f"<svg role=\"img\" aria-labelledby=\"ab-t ab-d\" "
        f"viewBox=\"0 0 {SVG_W} {height}\" "
        f"width=\"{SVG_W}\" height=\"{height}\" "
        f"xmlns=\"http://www.w3.org/2000/svg\">\n")
    parts.append(
        "<title id=\"ab-t\">Asset byte budget bars</title>\n")
    parts.append(
        f"<desc id=\"ab-d\">Horizontal bar chart of {c['rows']} asset "
        f"rows; {c['over']} exceed their byte budget. Bars are normalised "
        f"against the largest byte or budget value; dashed obsidian ticks "
        f"mark each row's budget.</desc>\n")
    parts.append(
        f"<line class=\"ab-baseline\" x1=\"{LABEL_W}\" y1=\"{TOP}\" "
        f"x2=\"{LABEL_W}\" y2=\"{TOP + len(rows) * (ROW_H + ROW_GAP)}\"/"
        ">\n")
    if not rows:
        parts.append(
            f"<text class=\"ab-empty\" x=\"{LABEL_W + 12}\" "
            f"y=\"{TOP + 22}\">no data rows (header-only CSV)</text>\n")
    for i, r in enumerate(rows):
        y = TOP + i * (ROW_H + ROW_GAP)
        w = round(r["bytes"] / denom * BAR_W, 1)
        tx = round(r["budget"] / denom * BAR_W, 1)
        cls = "ab-warn" if r["over"] else "ab-pass"
        vcls = "ab-over" if r["over"] else "ab-within"
        label = f"{r['page']} · {r['asset_type']}"
        tooltip = (f"{label}: {_fmt(r['bytes'])} B vs budget "
                   f"{_fmt(r['budget'])} B ({r['verdict']})")
        parts.append(f"<g><title>{esc(tooltip)}</title>\n")
        parts.append(
            f"<text class=\"ab-lbl\" x=\"{LABEL_W - 10}\" y=\"{y + 22}\" "
            f"text-anchor=\"end\">{esc(label)}</text>\n")
        parts.append(
            f"<rect class=\"{cls}\" x=\"{LABEL_W}\" y=\"{y}\" "
            f"width=\"{w}\" height=\"{ROW_H}\" rx=\"3\"/>\n")
        parts.append(
            f"<line class=\"ab-tick\" x1=\"{LABEL_W + tx}\" y1=\"{y - 3}\" "
            f"x2=\"{LABEL_W + tx}\" y2=\"{y + ROW_H + 3}\"/>\n")
        parts.append(
            f"<text class=\"ab-val\" x=\"{LABEL_W + w + 8}\" "
            f"y=\"{y + 22}\">{_fmt(r['bytes'])} B</text>\n")
        parts.append(
            f"<text class=\"{vcls}\" x=\"{SVG_W - RIGHT_W + 96}\" "
            f"y=\"{y + 22}\">{r['verdict']}</text>\n")
        parts.append("</g>\n")
    parts.append("</svg>\n</figure>\n")

    if state["findings"]:
        items = "".join(f"<li>{esc(f)}</li>" for f in state["findings"])
        parts.append(
            "<section class=\"ab-findings\"><h2>Findings</h2>"
            f"<ul>{items}</ul></section>\n")
    parts.append("</main>\n</body>\n</html>\n")
    return "".join(parts)


def json_payload(state: dict) -> dict:
    return {
        "schema": "l3-portfolio/asset-budget-bars/v1",
        "source": state["source"],
        "rc": state["rc"],
        "title": state["title"],
        "budget_default": state["budget_default"],
        "counts": state["counts"],
        "findings": state["findings"],
        "rows": state["rows"],
    }


# ------------------------------------------------------------------- CLI


def compute(text: str, source: str, budget: float, title: str) -> dict:
    if not (isinstance(budget, float) and math.isfinite(budget)
            and budget > 0):
        return {
            "source": source, "rc": 2, "title": title,
            "budget_default": budget,
            "counts": {"rows": 0, "over": 0, "total_bytes": 0},
            "findings": ["bad_budget"], "rows": [],
        }
    t = title.strip()
    if not t:
        return {
            "source": source, "rc": 2, "title": title,
            "budget_default": budget,
            "counts": {"rows": 0, "over": 0, "total_bytes": 0},
            "findings": ["bad_title"], "rows": [],
        }
    return validate(text, source, budget, t)


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv_file", help="the asset byte-budget CSV")
    ap.add_argument("--budget", type=float, default=DEFAULT_BUDGET,
                    help="default per-row budget in bytes "
                         "(default 200000)")
    ap.add_argument("--title", default=None,
                    help="page title (default: the CSV file stem)")
    ap.add_argument("--out", help="write the page here (byte parity)")
    ap.add_argument("--format", choices=("html", "json", "both"),
                    default="html")
    ap.add_argument("--report", action="store_true",
                    help="print the envelope JSON to stderr")
    args = ap.parse_args(argv)

    try:
        with open(args.csv_file, encoding="utf-8-sig") as f:
            text = f.read()
    except OSError:
        print("file_unreadable", file=sys.stderr)
        return 2
    title = args.title
    if title is None:
        title = os.path.splitext(os.path.basename(args.csv_file))[0]
    state = compute(text, args.csv_file, args.budget, title)

    if args.report:
        print(json.dumps(json_payload(state), ensure_ascii=False),
              file=sys.stderr)

    if args.format == "json":
        out = json.dumps(json_payload(state), indent=1, ensure_ascii=False)
    elif args.format == "both":
        out = render(state) + "\n" + json.dumps(
            json_payload(state), indent=1, ensure_ascii=False)
    else:
        out = render(state)

    if args.out:
        parent = os.path.dirname(args.out)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out)
    sys.stdout.write(out + "\n" if not out.endswith("\n") else out)
    return state["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
