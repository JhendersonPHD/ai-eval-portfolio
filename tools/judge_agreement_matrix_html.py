#!/usr/bin/env python3
"""judge_agreement_matrix_html.py — judge-agreement confusion-matrix HTML snippet CLI.

Wave 281 (ft5_l3_jobhunt_outreach_packs): synthetic LLM-judge vs human-label
counts (JSON document, schema ``l3-portfolio/judge-agreement-matrix/v1``) ->
an EMBEDDABLE dark-theme HTML SNIPPET with an inline-SVG heatmap (zero
external CDN), observed-agreement + Cohen's-kappa metrics, and a
Landis-Koch-style verdict badge. Pure stdlib (json/argparse/html/os/sys);
no clock -> byte-deterministic.

Complements (does not replace) tools/confusion_matrix_svg.py (wave 57:
standalone SVG file, per-cell contrast gate) — this tool targets the
snippet-embed use case: a recruiter-visible site surface drops the fragment
straight into a page, every CSS rule scoped under ``.jam``.

LAWS (each pinned in tools/test_judge_agreement_matrix_html.py):
- INPUT: positional JSON file ``{"title": str, "labels": [str]*n,
  "matrix": [[int]*n]*n}``; ``matrix[i][j]`` = human-label i x judge-label j
  count. Rows = human, columns = judge.
- ROW/COL-ORDER: labels render in INPUT order, never re-sorted.
- MATRIX-SHAPE: ``len(matrix) == len(labels)``; every row length n; cells
  non-bool int >= 0.
- TOTAL: sum(all cells); total == 0 -> fail-closed ``empty-matrix``.
- AGREEMENT: observed agreement = ``100*trace/total``, ``'%.1f'``.
- COHEN-KAPPA: ``pe = Sum(rm_i*cm_i)/total^2``; ``k = (po-pe)/(1-pe)``,
  ``'%.3f'``; ``pe == 1`` -> ``0.000`` (never div-by-zero).
- VERDICT (boundary INCLUSIVE; band words badge-only): k >= 0.80 ALMOST
  PERFECT #3fb950; >= 0.60 SUBSTANTIAL #4ade80; >= 0.40 MODERATE #d29922;
  > 0.00 FAIR #f0883e; else POOR #f85149.
- HEATMAP: cell fill = mix(#161b22, #3fb950, count/max) round-per-channel
  ``#rrggbb``; zero cell -> #161b22; max cell -> #3fb950.
- CONTRAST (per-cell, confusion_matrix_svg.py precedent): the count text
  fill is measured against the CELL fill — t >= 0.5 (inclusive) -> dark
  #0d1117, else light #e6edf3.
- DIAGONAL: the n judge==human cells carry ``class="jam-diag"``; CSS
  ``.jam-diag{stroke:#e3b341;stroke-width:2}``.
- MARGINALS: row totals (right total column), column totals (bottom total
  row), grand total; Sigma markers x4 (svg total-col header, svg total-row
  header, table corner th, tfoot corner th).
- ACCESSIBILITY: svg ``role="img"`` + numeric-only aria-label + ``<title>`` +
  ``<desc>``; visually-hidden mirror ``<table class="jam-sr">`` with
  ``<caption>``, ``scope="col"`` x(n+1), ``scope="row"`` x(n+1), ``<tfoot>``.
- SNIPPET: output starts ``<div class="jam">`` and ends ``</div>``; no
  DOCTYPE/html/body/script/link/@import; zero CDN; ``html.escape`` every
  node + attribute.
- GEOMETRY: LABEL_W=150 HEAD_H=44 CELL=64 TOTAL_W=90 TOTAL_H=50;
  ``viewBox = (LABEL_W + n*CELL + TOTAL_W) x (HEAD_H + n*CELL + TOTAL_H)``.
- PRINT: ``@media print`` paper inversion + ``print-color-adjust: exact``.
- CLI: ``--out PATH`` atomic (tmp + os.replace) + stdout receipt
  ``wrote PATH (N bytes)``; no ``--out`` -> snippet on stdout; ``--json`` ->
  payload-only ``{schema,title,labels,agreement_pct,kappa,verdict,cells,
  total,bytes}``; ``--title`` overrides; rc 0 success / 2 validation+IO.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/judge-agreement-matrix/v1"

LABEL_W = 150
HEAD_H = 44
CELL = 64
TOTAL_W = 90
TOTAL_H = 50

BASE_RGB = (0x16, 0x1B, 0x22)  # #161b22 — empty cell
PEAK_RGB = (0x3F, 0xB9, 0x50)  # #3fb950 — max cell
DARK_TEXT = "#0d1117"
LIGHT_TEXT = "#e6edf3"
LABEL_COLOR = "#c9d1d9"
MUTED_COLOR = "#8b949e"

# (threshold, band word, badge color) — boundary INCLUSIVE, first match wins.
BANDS = (
    (0.80, "ALMOST PERFECT", "#3fb950"),
    (0.60, "SUBSTANTIAL", "#4ade80"),
    (0.40, "MODERATE", "#d29922"),
)

STYLE = (
    "<style>"
    ".jam{background:#0d1117;color:#e6edf3;padding:16px;border:1px solid #30363d;"
    "border-radius:8px;font-family:system-ui,sans-serif}"
    ".jam-title{font-size:1.1em;font-weight:600;margin:0 0 8px}"
    ".jam-svg{max-width:100%;height:auto;display:block}"
    ".jam-sr{position:absolute;width:1px;height:1px;overflow:hidden;"
    "clip:rect(0 0 0 0);white-space:nowrap}"
    ".jam-diag{stroke:#e3b341;stroke-width:2}"
    ".jam-badge{display:inline-block;padding:2px 10px;border-radius:999px;"
    "font-weight:700;color:#0d1117;background:{badge};margin:10px 0 0}"
    ".jam-meta{color:#8b949e;font-size:0.9em;margin:8px 0 0}"
    "@media print{.jam{background:#fff;color:#111;print-color-adjust:exact;"
    "-webkit-print-color-adjust:exact}.jam-title{color:#111}.jam-meta{color:#444}}"
    "</style>"
)


def fail(kind: str, detail: str) -> None:
    print(f"jam: {kind}: {detail}", file=sys.stderr)
    raise SystemExit(2)


def mix(t: float) -> str:
    """Linear #161b22 -> #3fb950 blend at intensity t in [0,1], exact hex."""
    r, g, b = (round(a + (z - a) * t) for a, z in zip(BASE_RGB, PEAK_RGB))
    return f"#{r:02x}{g:02x}{b:02x}"


def validate(payload):
    """Return (title, labels, matrix) or fail-closed with a named kind."""
    if not isinstance(payload, dict):
        fail("missing-title", "payload is not a JSON object")
    if "title" not in payload:
        fail("missing-title", "no 'title' key")
    title = payload["title"]
    if not isinstance(title, str) or not title.strip():
        fail("empty-title", f"title must be a non-empty string, got {title!r}")
    if "labels" not in payload:
        fail("missing-labels", "no 'labels' key")
    labels = payload["labels"]
    if not isinstance(labels, list):
        fail("labels-not-list", f"labels must be a list, got {type(labels).__name__}")
    if not labels:
        fail("empty-labels", "labels is empty")
    if any(not isinstance(x, str) for x in labels):
        fail("labels-not-str", "every label must be a string")
    if len(set(labels)) != len(labels):
        fail("dup-label", f"labels must be unique, got {labels!r}")
    if "matrix" not in payload:
        fail("missing-matrix", "no 'matrix' key")
    matrix = payload["matrix"]
    if not isinstance(matrix, list):
        fail("matrix-not-list", f"matrix must be a list, got {type(matrix).__name__}")
    n = len(labels)
    for i, row in enumerate(matrix):
        if not isinstance(row, list):
            fail("row-not-list", f"row {i} must be a list, got {type(row).__name__}")
        if len(row) != n:
            fail("row-len-mismatch", f"row {i} has {len(row)} cells, expected {n}")
        for j, c in enumerate(row):
            if isinstance(c, bool):
                fail("bool-count", f"matrix[{i}][{j}] is a bool, expected int")
            if not isinstance(c, int):
                fail("count-not-int", f"matrix[{i}][{j}] = {c!r} is not an int")
            if c < 0:
                fail("negative-count", f"matrix[{i}][{j}] = {c} < 0")
    if len(matrix) != n:
        fail("row-len-mismatch", f"matrix has {len(matrix)} rows, expected {n}")
    return title, labels, matrix


def metrics(matrix, n: int):
    """Return (total, po, kappa). pe==1 -> kappa 0.0 (never div-by-zero)."""
    total = sum(sum(row) for row in matrix)
    if total == 0:
        fail("empty-matrix", "every cell is zero — nothing to audit")
    trace = sum(matrix[i][i] for i in range(n))
    po = trace / total
    rm = [sum(row) for row in matrix]
    cm = [sum(matrix[i][j] for i in range(n)) for j in range(n)]
    pe = sum(rm[j] * cm[j] for j in range(n)) / (total * total)
    kappa = 0.0 if pe == 1.0 else (po - pe) / (1.0 - pe)
    return total, po, kappa


def verdict_of(kappa: float):
    """Landis-Koch-style band; boundary INCLUSIVE; band word badge-only."""
    for threshold, word, color in BANDS:
        if kappa >= threshold:
            return word, color
    if kappa > 0.0:
        return "FAIR", "#f0883e"
    return "POOR", "#f85149"


def render(title: str, labels, matrix, total: int, po: float, kappa: float,
           verdict: str, badge: str) -> str:
    n = len(labels)
    esc = html.escape
    W = LABEL_W + n * CELL + TOTAL_W
    H = HEAD_H + n * CELL + TOTAL_H
    agr = f"{po * 100:.1f}"
    kap = f"{kappa:.3f}"
    aria = f"{title} — confusion matrix heatmap, agreement {agr}%, kappa {kap}"
    mx = max(max(row) for row in matrix)
    tx = LABEL_W + n * CELL + TOTAL_W // 2
    ty = HEAD_H + n * CELL + TOTAL_H // 2 + 5
    parts = ['<div class="jam">', STYLE.replace("{badge}", badge), '<figure class="jam-fig">',
             f'<figcaption class="jam-title">{esc(title)}</figcaption>',
             f'<svg class="jam-svg" role="img" aria-label="{esc(aria)}" '
             f'viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg">',
             f"<title>{esc(title)}</title>",
             f"<desc>{esc(title)}: {n}\u00d7{n} LLM-judge vs human-label confusion "
             f"matrix; rows are human labels, columns are judge labels; {total} items.</desc>"]
    # column headers (judge labels) + total-column Sigma
    for j, lab in enumerate(labels):
        x = LABEL_W + j * CELL + CELL // 2
        parts.append(
            f'<text x="{x}" y="{HEAD_H - 14}" fill="{LABEL_COLOR}" '
            f'text-anchor="middle" font-size="14">{esc(lab)}</text>')
    parts.append(
        f'<text x="{tx}" y="{HEAD_H - 14}" fill="{MUTED_COLOR}" '
        f'text-anchor="middle" font-size="14">\u03a3</text>')
    # row headers (human labels) + total-row Sigma
    for i, lab in enumerate(labels):
        y = HEAD_H + i * CELL + CELL // 2 + 5
        parts.append(
            f'<text x="{LABEL_W - 10}" y="{y}" fill="{LABEL_COLOR}" '
            f'text-anchor="end" font-size="14">{esc(lab)}</text>')
    parts.append(
        f'<text x="{LABEL_W - 10}" y="{ty}" fill="{MUTED_COLOR}" '
        f'text-anchor="end" font-size="14">\u03a3</text>')
    # heatmap cells + per-cell contrast text + diagonal stroke
    rm = [sum(row) for row in matrix]
    cm = [sum(matrix[i][j] for i in range(n)) for j in range(n)]
    for i in range(n):
        for j in range(n):
            c = matrix[i][j]
            t = c / mx
            x = LABEL_W + j * CELL + 2
            y = HEAD_H + i * CELL + 2
            cls = ' class="jam-diag"' if i == j else ""
            parts.append(
                f'<rect x="{x}" y="{y}" width="{CELL - 4}" height="{CELL - 4}" '
                f'rx="4" fill="{mix(t)}"{cls}/>')
            tcolor = DARK_TEXT if t >= 0.5 else LIGHT_TEXT
            parts.append(
                f'<text x="{x + (CELL - 4) // 2}" y="{y + (CELL - 4) // 2 + 5}" '
                f'fill="{tcolor}" text-anchor="middle" font-size="14">{c}</text>')
        parts.append(
            f'<text x="{tx}" y="{HEAD_H + i * CELL + CELL // 2 + 5}" '
            f'fill="{MUTED_COLOR}" text-anchor="middle" font-size="14">{rm[i]}</text>')
    for j in range(n):
        parts.append(
            f'<text x="{LABEL_W + j * CELL + CELL // 2}" y="{ty}" '
            f'fill="{MUTED_COLOR}" text-anchor="middle" font-size="14">{cm[j]}</text>')
    parts.append(
        f'<text x="{tx}" y="{ty}" fill="{LABEL_COLOR}" text-anchor="middle" '
        f'font-size="14">{total}</text>')
    parts.append("</svg>")
    # visually-hidden mirror table (screen-reader fallback)
    parts.append('<table class="jam-sr">')
    parts.append(f"<caption>{esc(title)} — judge vs human confusion counts</caption>")
    parts.append("<thead><tr><th scope=\"col\">human / judge</th>")
    for lab in labels:
        parts.append(f"<th scope=\"col\">{esc(lab)}</th>")
    parts.append("</tr></thead><tbody>")
    for i, lab in enumerate(labels):
        cells = "".join(f"<td>{matrix[i][j]}</td>" for j in range(n))
        parts.append(f'<tr><th scope="row">{esc(lab)}</th>{cells}</tr>')
    parts.append("</tbody><tfoot>")
    totals = "".join(f"<td>{cm[j]}</td>" for j in range(n))
    parts.append(f'<tr><th scope="row">\u03a3</th>{totals}</tr>')
    parts.append("</tfoot></table>")
    parts.append(f'<p class="jam-badge">{esc(verdict)}</p>')
    parts.append(
        f'<p class="jam-meta">agreement {agr}% · kappa {kap} · n={total} · '
        f"{n}\u00d7{n} judge-vs-human confusion (rows=human, cols=judge)</p>")
    parts.append("</figure>")
    parts.append("</div>")
    return "\n".join(parts) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Render a judge-agreement confusion-matrix HTML snippet "
                    "(inline SVG heatmap, zero CDN) from a JSON counts document.")
    ap.add_argument("json_path", help="path to the counts JSON document")
    ap.add_argument("--out", help="write the snippet to PATH (atomic) + receipt")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="emit the metrics payload instead of the snippet")
    ap.add_argument("--title", help="override the payload title")
    args = ap.parse_args(argv)

    try:
        raw = Path(args.json_path).read_text(encoding="utf-8")
    except OSError as exc:
        fail("bad-json", f"cannot read {args.json_path}: {exc}")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        fail("bad-json", f"{args.json_path}: {exc}")

    title, labels, matrix = validate(payload)
    if args.title is not None:
        if not args.title.strip():
            fail("empty-title", "--title must be non-empty")
        title = args.title

    n = len(labels)
    total, po, kappa = metrics(matrix, n)
    verdict, badge = verdict_of(kappa)
    snippet = render(title, labels, matrix, total, po, kappa, verdict, badge)

    if args.as_json:
        print(json.dumps({
            "schema": SCHEMA,
            "title": title,
            "labels": labels,
            "agreement_pct": round(po * 100, 1),
            "kappa": round(kappa, 3),
            "verdict": verdict,
            "cells": total,
            "total": total,
            "bytes": len(snippet),
        }, indent=2))
        return 0

    if args.out:
        tmp = args.out + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(snippet)
            os.replace(tmp, args.out)
        except OSError as exc:
            fail("bad-out", f"cannot write {args.out}: {exc}")
        print(f"wrote {args.out} ({len(snippet)} bytes)")
        return 0

    sys.stdout.write(snippet)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
