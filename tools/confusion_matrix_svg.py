#!/usr/bin/env python3
"""confusion_matrix_svg.py — accessible dark-theme confusion-matrix SVG CLI.

Wave 57 HARD PIVOT deliverable (mm2_visual_media_qa): pure-Python stdlib
(json/argparse/sys), zero deps, read-only on the input — renders a WCAG
compliant dark-theme confusion matrix from a JSON counts document
(schema ``l3-portfolio/confusion-matrix/v1``).

WHY THIS TOOL EXISTS. The portfolio already ships confusion matrices, but each
one is hand-rolled inside a project (`projects/judge-agreement-toolkit/`,
`projects/rag-faithfulness-lab/`) and none of them can be checked for the
defect class that matters most in a heatmap: **the cell label is painted on
the CELL FILL, not on the page background.** `scripts/check_svg_contrast.py`
(A4) judges every text fill against the diagram backdrop only, so a chart
whose labels are dark-on-light-cell silently PASSES that gate while failing
SC 1.4.3 in the rendered image. This tool therefore computes the text-vs-CELL
contrast itself, picks the label color per cell from that measurement, refuses
to emit an SVG when any cell is below 4.5:1, and publishes every ratio in the
`--json` payload.

Input schema:
  {"title": str (optional),
   "row_label": str (optional, default "actual"),
   "col_label": str (optional, default "predicted"),
   "labels": [str, ...]            # 2..8 unique non-empty class names
   "counts": [[int, ...], ...]}    # N x N, row = actual, col = predicted,
                                   # ints >= 0, bool rejected

Laws (pinned by test_confusion_matrix_svg.py):
  * schema law — top level an object; `labels` a list of 2..8 unique non-empty
    strings; `counts` an N x N list of lists of non-negative ints (bool
    rejected) with N == len(labels); `title`/`row_label`/`col_label` strings
    when present; any break -> rc 1 + stderr message, nothing written.
  * empty law — a matrix whose grand total is 0 is not a matrix: rc 3, no SVG,
    no file written.
  * orientation law — rows are ACTUAL, columns are PREDICTED; the diagonal is
    correct; `accuracy == trace / total`.
  * cell text law — every cell prints the raw count (line 1) and the ROW share
    as a percentage (line 2, "0.0%".. "100.0%", one decimal); a row whose total
    is 0 prints an em dash instead of a percentage. Counts are printed in
    EVERY cell, so colour is never the only channel.
  * colour law — the cell fill is a 2-stop sRGB ramp lerp from RAMP_LOW
    (count 0) to RAMP_HIGH (count == max cell), monotone in relative luminance;
    the ramp is a function of the COUNT, never of the row share.
  * contrast law — the label colour of a cell is whichever of TEXT_LIGHT /
    TEXT_DARK has the higher WCAG 2.x ratio against THAT CELL'S fill, and the
    winner must reach >= 4.5 (SC 1.4.3 AA). Every painted text colour also
    reaches >= 4.5 against the page background, so the sibling
    `check_svg_contrast.py` A4 gate and the real per-cell contrast agree.
  * border law — every cell carries a 1px stroke in BORDER, whose ratio against
    the page background is >= 3.0 (SC 1.4.11), so cell boundaries do not depend
    on adjacent fill deltas.
  * diagonal law — correct cells (r == c) carry a second, thicker inset stroke
    (never colour alone), and the legend names that marker in words.
  * marginal law — the right column prints each row total and the bottom row
    prints each column total; the footer prints n and accuracy.
  * label law — painted row/column labels are truncated to LABEL_MAX chars
    with a trailing horizontal ellipsis; the untruncated name stays in the
    owning `<title>`.
  * accessibility law — root `<svg role="img" aria-label>` with a non-empty
    `<title>` AND `<desc>` as the first two children; every cell `<g>` carries
    its own `<title>` "actual A, predicted B: n (p% of row)". All text is
    XML-escaped.
  * legend law — the ramp legend and the diagonal-key legend are painted
    BELOW the bottom totals row, never inside the cell block.
  * bin law — the ramp legend names INTEGER count ranges, not only the two
    ends (a gradient legend with no numbers is a named accessibility
    anti-pattern): `count_bins` tiles [0, max_cell] into
    min(LEGEND_BINS, max_cell + 1) adjacent inclusive ranges, and each swatch
    is the ramp colour of that range's LARGEST count, so every swatch is a
    colour the ramp really produces (the top bin's swatch is the maximum
    cell's own fill).
  * width law — the canvas width is the max of the grid width and the
    conservative painted width of the footer, the legend caption, the
    diagonal key and the bin row, so no text can run past the viewBox.
  * determinism — same input -> byte-identical SVG; no timestamps.
  * rc law — 0 rendered (or --check match) / 1 validation, IO or --check
    drift / 2 usage / 3 empty matrix.
  * --json payload {input, title, n, accuracy, labels, counts, row_totals,
    col_totals, max_cell, cells[{r, c, count, row_share, fill, text,
    ratio_text_vs_cell, ratio_text_vs_bg}], contrast{min_ratio_text_vs_cell,
    min_ratio_text_vs_bg, border_vs_bg}, width, height}; --json suppresses the
    SVG-to-stdout dump.

Research anchors (search_hub --mode web, 2026-12-21): WCAG 2.2 SC 1.4.3
contrast minimum <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>
and SC 1.4.11 non-text contrast
<https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html>.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/confusion-matrix/v1"

# --- Obsidian graphite palette (site/style.css :root + sibling tools) ------
BG = "#0b0f15"          # page backdrop (covering rect)
RAMP_LOW = "#162030"    # count == 0
RAMP_HIGH = "#1a6f90"   # count == max cell; luminance 0.1360, i.e. under the
                        # 0.1577 ceiling above which TEXT_LIGHT drops below
                        # 4.5:1 (measured, not eyeballed — see the contrast law)
BORDER = "#5c6e88"      # cell stroke, >= 3:1 vs BG
TEXT_LIGHT = "#eef2f8"  # --l-fg
TEXT_DARK = "#0b0f15"   # same as BG: dark-on-light-cell fallback
MUTED = "#b9c5d8"       # --l-fg-2, axis names / footer
DIAG = "#f7b955"        # --l-am, diagonal inset stroke

FONT_STACK = ("system-ui,-apple-system,'Segoe UI',Inter,Roboto,"
              "'Helvetica Neue',Arial,sans-serif")

# --- crisp integer geometry ------------------------------------------------
CELL = 104
GAP = 2
PITCH = CELL + GAP
TOTAL_H = 38            # bottom column-totals row height
TOTAL_W = 96            # right row-totals column width
TOP = 76                # column-label gutter
PAD = 16
LABEL_MAX = 18
COUNT_FS = 22
PCT_FS = 12
LABEL_FS = 13
AXIS_FS = 12
FOOT_FS = 13
LEGEND_H = 34
LEGEND_BAR_W = 220
LEGEND_BAR_H = 14
LEGEND_BINS = 4
LEGEND_SWATCH_W = 26
LEGEND_BIN_GAP = 18
LEGEND_CAPTION_H = 20
CHAR_W = 0.62          # conservative text-width heuristic, per font-size unit
MIN_GUTTER = 120
MAX_GUTTER = 220
GUTTER_CHAR_W = 8
AA = 4.5                # SC 1.4.3
NON_TEXT = 3.0          # SC 1.4.11


# --- colour + contrast ----------------------------------------------------
def _esc(s: str) -> str:
    """XML-escape text content and attribute values."""
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;"))


def _hex_to_rgb(h: str) -> Tuple[int, int, int]:
    s = h.lstrip("#")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % rgb


def _lin(c: float) -> float:
    """Linearise one sRGB channel (0..1), 0.04045 breakpoint (WCAG 2.x)."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_lum(hex_color: str) -> float:
    """BT.709 relative luminance of a #rrggbb colour."""
    r, g, b = (v / 255.0 for v in _hex_to_rgb(hex_color))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def wcag_ratio(fg: str, bg: str) -> float:
    """WCAG 2.x contrast ratio CR = (L_lighter + .05) / (L_darker + .05)."""
    a, b = rel_lum(fg), rel_lum(bg)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def ramp_color(t: float) -> str:
    """2-stop sRGB lerp, t in [0, 1] (0 = RAMP_LOW, 1 = RAMP_HIGH)."""
    if t < 0.0 or t > 1.0:
        raise ValueError("ramp position out of [0, 1]")
    lo, hi = _hex_to_rgb(RAMP_LOW), _hex_to_rgb(RAMP_HIGH)
    rgb = tuple(int(round(lo[i] + (hi[i] - lo[i]) * t)) for i in range(3))
    return _rgb_to_hex(rgb)  # type: ignore[arg-type]


def pick_text(cell_fill: str) -> Tuple[str, float]:
    """Label colour for a cell: the candidate with the higher ratio vs the
    CELL fill. Returns (colour, ratio)."""
    best, best_ratio = TEXT_LIGHT, wcag_ratio(TEXT_LIGHT, cell_fill)
    dark_ratio = wcag_ratio(TEXT_DARK, cell_fill)
    if dark_ratio > best_ratio:
        best, best_ratio = TEXT_DARK, dark_ratio
    return best, best_ratio


# --- schema ---------------------------------------------------------------
def load_matrix(path: str) -> Dict[str, Any]:
    """Read + validate the counts JSON; ValueError on any law break."""
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        raise ValueError("top level must be an object")
    for key in ("title", "row_label", "col_label"):
        if key in doc and not isinstance(doc[key], str):
            raise ValueError(f"{key} must be a string when present")
    labels = doc.get("labels")
    if not isinstance(labels, list):
        raise ValueError("labels must be a list")
    if not 2 <= len(labels) <= 8:
        raise ValueError("labels must hold 2..8 classes")
    for lab in labels:
        if not isinstance(lab, str) or not lab.strip():
            raise ValueError("every label must be a non-empty string")
    if len(set(labels)) != len(labels):
        raise ValueError("labels must be unique")
    counts = doc.get("counts")
    if not isinstance(counts, list) or len(counts) != len(labels):
        raise ValueError("counts must be an N x N list with N == len(labels)")
    for row in counts:
        if not isinstance(row, list) or len(row) != len(labels):
            raise ValueError("every counts row must hold exactly N ints")
        for v in row:
            if isinstance(v, bool):
                raise ValueError("counts must be plain ints (no bool)")
            if not isinstance(v, int) or v < 0:
                raise ValueError("counts must be non-negative ints")
    return {
        "title": doc.get("title") or "Confusion matrix",
        "row_label": doc.get("row_label") or "actual",
        "col_label": doc.get("col_label") or "predicted",
        "labels": list(labels),
        "counts": [list(r) for r in counts],
    }


def analyse(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Derive totals, shares, colours and per-cell contrast ratios."""
    labels, counts = doc["labels"], doc["counts"]
    n = len(labels)
    row_totals = [sum(r) for r in counts]
    col_totals = [sum(counts[r][c] for r in range(n)) for c in range(n)]
    total = sum(row_totals)
    if total == 0:
        raise EmptyMatrix("grand total is 0 — not a matrix")
    max_cell = max(max(r) for r in counts)
    cells: List[Dict[str, Any]] = []
    for r in range(n):
        for c in range(n):
            count = counts[r][c]
            row_share = (count / row_totals[r]) if row_totals[r] else None
            fill = ramp_color(count / max_cell)
            text, ratio_cell = pick_text(fill)
            cells.append({
                "r": r, "c": c, "count": count, "row_share": row_share,
                "fill": fill, "text": text,
                "ratio_text_vs_cell": round(ratio_cell, 3),
                "ratio_text_vs_bg": round(wcag_ratio(text, BG), 3),
            })
    correct = sum(counts[i][i] for i in range(n))
    return {
        "labels": labels, "counts": counts, "n_classes": n,
        "row_totals": row_totals, "col_totals": col_totals,
        "total": total, "max_cell": max_cell, "correct": correct,
        "accuracy": correct / total, "cells": cells,
        "bins": count_bins(max_cell),
        "contrast": {
            "min_ratio_text_vs_cell": min(c["ratio_text_vs_cell"] for c in cells),
            "min_ratio_text_vs_bg": min(c["ratio_text_vs_bg"] for c in cells),
            "border_vs_bg": round(wcag_ratio(BORDER, BG), 3),
        },
    }


class EmptyMatrix(ValueError):
    """Raised when the grand total is 0 (rc 3)."""


def count_bins(max_cell: int) -> List[Tuple[int, int]]:
    """Partition [0, max_cell] into inclusive integer ranges for the legend.

    The bin count is min(LEGEND_BINS, max_cell + 1) — fewer bins when the
    counts are too small to split. The width is ceil((max_cell + 1) / k), so
    every bin is non-empty and the count never exceeds k. The ranges tile
    [0, max_cell]: the first starts at 0, the last ends at max_cell, and
    consecutive ranges are adjacent (next.lo == prev.hi + 1).
    """
    if max_cell <= 0:
        return [(0, 0)]
    k = min(LEGEND_BINS, max_cell + 1)
    step = -(-(max_cell + 1) // k)   # ceil over the max_cell + 1 integers
    bins: List[Tuple[int, int]] = []
    lo = 0
    while lo <= max_cell:
        hi = min(lo + step - 1, max_cell)
        bins.append((lo, hi))
        lo = hi + 1
    return bins


def _trunc(label: str) -> str:
    return label if len(label) <= LABEL_MAX else label[:LABEL_MAX - 1] + "\u2026"


def _text_w(s: str, font_size: int) -> int:
    """Conservative painted width of `s` — an upper bound, never a guess that
    could let text run past the viewBox (no browser measures text offline)."""
    return int(-(-len(s) * font_size * CHAR_W // 1))


def _bin_label(lo: int, hi: int) -> str:
    return str(lo) if lo == hi else f"{lo}-{hi}"


def _fmt_pct(share: Optional[float]) -> str:
    return "\u2014" if share is None else f"{share * 100:.1f}%"


# --- render ---------------------------------------------------------------
def render_svg(doc: Dict[str, Any], a: Dict[str, Any]) -> str:
    labels = a["labels"]
    n = a["n_classes"]
    longest = max(len(l) for l in labels)
    gutter = max(MIN_GUTTER, min(MAX_GUTTER, PAD + GUTTER_CHAR_W * min(longest, LABEL_MAX)))
    block_w = n * PITCH - GAP
    grid_w = gutter + block_w + TOTAL_W + PAD * 2
    # the footer and the legend caption are wider than the grid on small
    # matrices, so the canvas is the max of every painted text row
    footer_txt = (f'n = {a["total"]} \u00b7 accuracy = {a["accuracy"] * 100.0:.1f}% '
                  f'({a["correct"]}/{a["total"]}) \u00b7 rows = {doc["row_label"]}, '
                  f'columns = {doc["col_label"]}')
    caption = "cell fill = count, binned (the ramp itself is continuous)"
    diag_txt = (f'amber frame = {doc["row_label"]} equals {doc["col_label"]} '
                f'(correct)')
    text_w = max(_text_w(footer_txt, FOOT_FS), _text_w(caption, AXIS_FS),
                 _text_w(diag_txt, AXIS_FS) + LEGEND_BAR_H + 12)
    bins = a["bins"]
    bins_w = sum(LEGEND_SWATCH_W + 6 + _text_w(_bin_label(lo, hi), AXIS_FS)
                 + LEGEND_BIN_GAP for lo, hi in bins) - LEGEND_BIN_GAP
    x0 = gutter + PAD          # every painted text row starts here, not at 0
    y0 = TOP
    # every one of those rows is painted from x0, not from the left edge
    width = max(grid_w, x0 + text_w + PAD, x0 + bins_w + PAD)
    legend_top = TOP + n * PITCH - GAP + TOTAL_H + PAD
    height = legend_top + LEGEND_CAPTION_H + LEGEND_H * 2 + FOOT_FS + PAD * 2

    out: List[str] = []
    w = out.append
    w(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
      f'viewBox="0 0 {width} {height}" role="img" '
      f'aria-label="{_esc(doc["title"])}">')
    w(f'<title>{_esc(doc["title"])}</title>')
    acc = a["accuracy"] * 100.0
    w(f'<desc>{_esc(doc["row_label"])} rows by {_esc(doc["col_label"])} columns over '
      f'{n} classes, n = {a["total"]}, accuracy = {acc:.1f} percent. Every cell prints '
      f'its count and its share of the row. The inset amber frame marks cells where '
      f'{_esc(doc["row_label"])} equals {_esc(doc["col_label"])}.</desc>')
    w(f'<rect x="0" y="0" width="{width}" height="{height}" fill="{BG}"/>')
    w(f'<g font-family="{FONT_STACK}">')

    # axis names + column labels
    w(f'<text x="{x0}" y="{PAD + AXIS_FS}" font-size="{AXIS_FS}" fill="{MUTED}">'
      f'{_esc(doc["col_label"])} \u2192</text>')
    w(f'<text x="{PAD}" y="{y0 + (n * PITCH) // 2}" font-size="{AXIS_FS}" '
      f'fill="{MUTED}" text-anchor="start" '
      f'transform="rotate(-90 {PAD} {y0 + (n * PITCH) // 2})">'
      f'{_esc(doc["row_label"])} \u2192</text>')
    for c, lab in enumerate(labels):
        cx = x0 + c * PITCH + CELL // 2
        w(f'<g><title>{_esc(doc["col_label"])}: {_esc(lab)}</title>'
          f'<text x="{cx}" y="{y0 - 12}" font-size="{LABEL_FS}" fill="{TEXT_LIGHT}" '
          f'text-anchor="middle">{_esc(_trunc(lab))}</text></g>')
    for r, lab in enumerate(labels):
        cy = y0 + r * PITCH + CELL // 2 + 5
        w(f'<g><title>{_esc(doc["row_label"])}: {_esc(lab)}</title>'
          f'<text x="{x0 - 10}" y="{cy}" font-size="{LABEL_FS}" fill="{TEXT_LIGHT}" '
          f'text-anchor="end">{_esc(_trunc(lab))}</text></g>')

    # cells
    for cell in a["cells"]:
        r, c = cell["r"], cell["c"]
        x = x0 + c * PITCH
        y = y0 + r * PITCH
        pct = _fmt_pct(cell["row_share"])
        name = (f'{_esc(doc["row_label"])} {_esc(labels[r])}, '
                f'{_esc(doc["col_label"])} {_esc(labels[c])}: '
                f'{cell["count"]} ({pct} of row)')
        w(f'<g><title>{name}</title>')
        w(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" fill="{cell["fill"]}" '
          f'stroke="{BORDER}" stroke-width="1" shape-rendering="crispEdges"/>')
        if r == c:
            w(f'<rect x="{x + 5}" y="{y + 5}" width="{CELL - 10}" height="{CELL - 10}" '
              f'fill="none" stroke="{DIAG}" stroke-width="2"/>')
        w(f'<text x="{x + CELL // 2}" y="{y + CELL // 2}" font-size="{COUNT_FS}" '
          f'font-weight="600" fill="{cell["text"]}" text-anchor="middle">'
          f'{cell["count"]}</text>')
        w(f'<text x="{x + CELL // 2}" y="{y + CELL // 2 + PCT_FS + 6}" '
          f'font-size="{PCT_FS}" fill="{cell["text"]}" text-anchor="middle">'
          f'{pct}</text>')
        w('</g>')

    # marginals
    tx = x0 + block_w + GAP + TOTAL_W // 2
    w(f'<text x="{tx}" y="{y0 - 12}" font-size="{AXIS_FS}" fill="{MUTED}" '
      f'text-anchor="middle">row total</text>')
    for r in range(n):
        cy = y0 + r * PITCH + CELL // 2 + 5
        w(f'<text x="{tx}" y="{cy}" font-size="{LABEL_FS}" fill="{TEXT_LIGHT}" '
          f'text-anchor="middle">{a["row_totals"][r]}</text>')
    ty = y0 + n * PITCH - GAP + GAP + TOTAL_H // 2 + 5
    for c in range(n):
        cx = x0 + c * PITCH + CELL // 2
        w(f'<text x="{cx}" y="{ty}" font-size="{LABEL_FS}" fill="{TEXT_LIGHT}" '
          f'text-anchor="middle">{a["col_totals"][c]}</text>')
    w(f'<text x="{tx}" y="{ty}" font-size="{LABEL_FS}" fill="{MUTED}" '
      f'text-anchor="middle">{a["total"]}</text>')

    # legend: binned ramp with NUMBERED ranges, then the diagonal key.
    # Both rows sit BELOW the bottom totals row, never inside the cell block.
    ly = legend_top + LEGEND_CAPTION_H
    w(f'<text x="{x0}" y="{ly - 6}" font-size="{AXIS_FS}" fill="{MUTED}">'
      f'cell fill = count, binned (the ramp itself is continuous)</text>')
    lx = x0
    for lo, hi in a["bins"]:
        label = _bin_label(lo, hi)
        sw = LEGEND_SWATCH_W
        # swatch = the ramp colour of the bin's LARGEST count, so the legend
        # swatch is a colour that really occurs on the chart
        w(f'<g><title>count {label}</title>'
          f'<rect x="{lx}" y="{ly}" width="{sw}" height="{LEGEND_BAR_H}" '
          f'fill="{ramp_color(hi / a["max_cell"])}" '
          f'stroke="{BORDER}" stroke-width="1" shape-rendering="crispEdges"/>'
          f'<text x="{lx + sw + 6}" y="{ly + LEGEND_BAR_H - 2}" '
          f'font-size="{AXIS_FS}" fill="{MUTED}">{label}</text></g>')
        lx += sw + 6 + _text_w(label, AXIS_FS) + LEGEND_BIN_GAP
    ly2 = ly + LEGEND_H
    w(f'<rect x="{x0}" y="{ly2}" width="{LEGEND_BAR_H}" height="{LEGEND_BAR_H}" '
      f'fill="{RAMP_LOW}" stroke="{BORDER}" stroke-width="1" '
      f'shape-rendering="crispEdges"/>')
    w(f'<rect x="{x0 + 3}" y="{ly2 + 3}" width="{LEGEND_BAR_H - 6}" '
      f'height="{LEGEND_BAR_H - 6}" fill="none" stroke="{DIAG}" stroke-width="2"/>')
    w(f'<text x="{x0 + LEGEND_BAR_H + 12}" y="{ly2 + LEGEND_BAR_H - 2}" '
      f'font-size="{AXIS_FS}" fill="{MUTED}">amber frame = '
      f'{_esc(doc["row_label"])} equals {_esc(doc["col_label"])} (correct)</text>')

    # footer
    fy = ly2 + LEGEND_H + FOOT_FS
    w(f'<text x="{x0}" y="{fy}" font-size="{FOOT_FS}" fill="{TEXT_LIGHT}">'
      f'n = {a["total"]} \u00b7 accuracy = {acc:.1f}% ({a["correct"]}/{a["total"]}) '
      f'\u00b7 rows = {_esc(doc["row_label"])}, columns = {_esc(doc["col_label"])}</text>')
    w('</g></svg>')
    return "\n".join(out) + "\n"


def build(path: str) -> Tuple[Dict[str, Any], Dict[str, Any], str]:
    """load -> analyse -> render; enforces the contrast + border laws."""
    doc = load_matrix(path)
    a = analyse(doc)
    con = a["contrast"]
    if con["min_ratio_text_vs_cell"] < AA:
        raise ValueError(
            f"cell label contrast {con['min_ratio_text_vs_cell']} below {AA} "
            "(SC 1.4.3) — refusing to emit")
    if con["min_ratio_text_vs_bg"] < AA:
        raise ValueError(
            f"label contrast vs page {con['min_ratio_text_vs_bg']} below {AA}")
    if con["border_vs_bg"] < NON_TEXT:
        raise ValueError(
            f"cell border contrast {con['border_vs_bg']} below {NON_TEXT} "
            "(SC 1.4.11)")
    return doc, a, render_svg(doc, a)


def payload(path: str, doc: Dict[str, Any], a: Dict[str, Any],
            svg: str) -> Dict[str, Any]:
    """The --json measurement envelope."""
    head = svg.split("\n", 1)[0]
    width = head.split('width="', 1)[1].split('"', 1)[0]
    height = head.split('height="', 1)[1].split('"', 1)[0]
    return {
        "schema": SCHEMA,
        "input": path,
        "title": doc["title"],
        "row_label": doc["row_label"],
        "col_label": doc["col_label"],
        "n": a["total"],
        "correct": a["correct"],
        "accuracy": a["accuracy"],
        "labels": a["labels"],
        "counts": a["counts"],
        "row_totals": a["row_totals"],
        "col_totals": a["col_totals"],
        "max_cell": a["max_cell"],
        "cells": a["cells"],
        "contrast": a["contrast"],
        "width": int(width),
        "height": int(height),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--input", help="counts JSON (schema " + SCHEMA + ")")
    ap.add_argument("--out", help="write the SVG here instead of stdout")
    ap.add_argument("--check", help="compare a committed SVG byte-for-byte")
    ap.add_argument("--json", action="store_true",
                    help="print the measurement payload, not the SVG")
    args = ap.parse_args(argv)

    if not args.input:
        print("error: --input is required", file=sys.stderr)
        return 2
    try:
        doc, a, svg = build(args.input)
    except EmptyMatrix as exc:
        print(f"empty: {exc}", file=sys.stderr)
        return 3
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.check:
        try:
            with open(args.check, encoding="utf-8") as fh:
                committed = fh.read()
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if committed != svg:
            print(f"drift: {args.check} differs from a fresh render",
                  file=sys.stderr)
            return 1
        print(f"ok: {args.check} matches a fresh render")
        return 0

    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(svg)
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    if args.json:
        print(json.dumps(payload(args.input, doc, a, svg), indent=2,
                         sort_keys=True))
    elif not args.out:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
