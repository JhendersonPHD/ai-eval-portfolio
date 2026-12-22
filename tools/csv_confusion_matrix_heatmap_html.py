#!/usr/bin/env python3
"""csv_confusion_matrix_heatmap_html.py — normalized confusion-matrix heatmap CLI.

Wave 117 deliverable (mm4_ci_portfolio): pure-Python stdlib (csv/json/argparse/
sys/re), zero deps, zero external CDN. Reads a WIDE confusion-count CSV
(rows = ACTUAL, columns = PREDICTED) and writes ONE dark-theme, printable HTML
page whose inline SVG is a NORMALIZED accessible confusion-matrix heatmap, plus
a timestamp-free `results.json` envelope.

WHY THIS TOOL EXISTS NEXT TO `confusion_matrix_svg.py` (wave 57). That tool
takes JSON and answers "what do these counts look like". This one takes the
CSV an eval pipeline actually emits and answers the question that gets a
confusion matrix wrong: **normalized by what?** The same counts read as row
shares (per-class recall), column shares (per-class precision), shares of the
whole, or raw counts tell four different stories, and a reader shown only one
of them cannot tell which question was asked. So the mode is a LAW, it is
painted in the SVG's own `<desc>` and legend, and a normalization-comparison
table plus an imbalance flag ship on every page — the trap is disclosed, not
hidden behind a toggle.

Input CSV (wide, header row REQUIRED):

    actual,label_a,label_b,label_c
    label_a,42,5,3
    label_b,7,38,5
    label_c,2,4,44

The header's first field is the corner label (any string; it names the row
axis). The remaining header fields are the PREDICTED labels. Each data row's
first field is the ACTUAL label.

Laws (each one pinned by tools/test_csv_confusion_matrix_heatmap_html.py):

  1. CSV LAW — header present; 2..8 unique non-empty predicted labels; every
     data row the same width; actual labels the SAME SET as predicted (order
     free, duplicates fatal); counts non-negative ints (bool rejected).
     Any break -> rc 1, `cm:`-prefixed stderr line, nothing written.
  2. ORIENTATION LAW — rows are ACTUAL, columns PREDICTED, painted as axis
     titles; the diagonal is "correct"; `accuracy == trace / total`.
  3. NORMALIZATION LAW — `--normalize {row,col,total,none}`, default `row`.
     row = cell / row total; col = cell / col total; total = cell / grand
     total; none = raw counts. Shares are rounded to one decimal at render
     time; the unrounded float ships under `share_raw`. The mode is named in
     the SVG `<desc>`, the legend caption and the page caption.
  4. ZERO-DENOMINATOR LAW — a row or column whose total is 0 prints an em
     dash for its share, never `0.0%` and never a ZeroDivisionError.
  5. CONTRAST LAW — the cell's label colour is whichever of TEXT_LIGHT /
     TEXT_DARK has the HIGHER WCAG 2.x ratio against THAT CELL'S fill (not
     the page), and the winner must reach >= 4.5 (SC 1.4.3 AA). Every painted
     page colour also reaches >= 4.5 against the page background.
  6. DIAGONAL LAW — correct cells carry a thicker inset stroke in DIAG; the
     legend names that marker in words, so "correct" never depends on colour.
  7. MARGINAL LAW — the right column prints each ROW total and the bottom row
     each COLUMN total (raw counts, never normalized); the footer prints n and
     accuracy.
  8. BIN LAW — the ramp legend names VALUE RANGES, not only the two ends, and
     each swatch is the ramp colour of that range's LARGEST value, so every
     swatch is a colour the ramp really produces.
  9. DOCUMENT-ORDER LAW — labels render in CSV order; nothing is ever sorted.
 10. ACCESSIBILITY LAW — root `<svg role="img" aria-label>` whose first two
     children are a non-empty `<title>` and `<desc>`; every cell `<g>` carries
     its own `<title>`; and the page ships a full data TABLE as the
     screen-reader twin of the picture.
 11. TRAP LAW — every page carries the per-class normalization-comparison
     table AND an imbalance flag: when max/min row total >= 10 (or any row
     total < 30) the row shares are noisy and the page says so in words.
 12. PRINT LAW — the `@media print` block is ALWAYS emitted; printable is a
     property of the artefact, not of a flag.
 13. ZERO-EXTERNAL-REF LAW — no `script`, `link`, `src=`, `@import`, `url(`,
     `xmlns`, and no `http` substring anywhere in the page.
 14. DETERMINISM LAW — same input -> byte-identical HTML and results.json; no
     timestamps, no cwd dependence.
 15. RC LAW — 0 rendered / 1 validation, IO or `--check` drift / 2 usage /
     3 empty matrix (grand total 0).

Research anchors (search_hub --mode web, 2026-12-21): normalization traps and
the hard limits of confusion-matrix analysis
<https://www.bestaiweb.ai/class-imbalance-normalization-traps-and-the-hard-
limits-of-confusion-matrix-analysis/> and how to normalize a confusion matrix
<https://www.geeksforgeeks.org/how-to-normalize-a-confusion-matrix/>; WCAG 2.2
SC 1.4.3 contrast minimum
<https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/csv-confusion-heatmap/v1"
MODES = ("row", "col", "total", "none")

# --- Obsidian graphite palette (site/style.css :root + sibling tools) ------
BG = "#0b0f15"          # page backdrop
CARD = "#11151d"        # card / table head
RAMP_LOW = "#162030"    # normalized value 0
RAMP_HIGH = "#1a6f90"   # normalized value 1; luminance 0.1360, under the
                        # ceiling above which TEXT_LIGHT drops below 4.5:1
BORDER = "#5c6e88"      # cell stroke, >= 3:1 vs BG (SC 1.4.11)
TEXT_LIGHT = "#eef2f8"
TEXT_DARK = "#0b0f15"
FG = "#e6edf3"          # page text
MUTED = "#b9c5d8"       # secondary text
DIAG = "#f7b955"        # diagonal inset stroke
EM_DASH = "\u2014"

FONT_STACK = ("system-ui,-apple-system,'Segoe UI',Inter,Roboto,"
              "'Helvetica Neue',Arial,sans-serif")

# --- crisp integer geometry ------------------------------------------------
CELL = 96
GAP = 2
PITCH = CELL + GAP
TOTAL_W = 92            # right row-totals column width
TOTAL_H = 36            # bottom column-totals row height
TOP = 74                # column-label gutter
LEFT = 108              # row-label gutter
LABEL_MAX = 14
LEGEND_BINS = 6

LAWS = [
    "CSV LAW: header present; 2..8 unique non-empty predicted labels; equal "
    "row widths; actual labels the SAME SET as predicted; counts non-negative "
    "ints (bool rejected). Any break -> rc 1 + 'cm:' stderr, nothing written.",
    "ORIENTATION LAW: rows = ACTUAL, columns = PREDICTED, painted as axis "
    "titles; the diagonal is correct; accuracy == trace / total.",
    "NORMALIZATION LAW: --normalize {row,col,total,none} (default row); shares "
    "rounded to 1 decimal at render time, unrounded under share_raw; the mode "
    "is named in the <desc>, the legend caption and the page caption.",
    "ZERO-DENOMINATOR LAW: a zero-total row or column prints an em dash for "
    "its share, never 0.0% and never a ZeroDivisionError.",
    "CONTRAST LAW: a cell's label colour is the higher-contrast of "
    "TEXT_LIGHT/TEXT_DARK against THAT CELL'S fill and must reach >= 4.5 "
    "(SC 1.4.3 AA); every painted page colour also reaches >= 4.5 vs the page.",
    "DIAGONAL LAW: correct cells carry a thicker inset stroke in DIAG and the "
    "legend names that marker in words, so correctness never depends on colour.",
    "MARGINAL LAW: row totals paint on the right, column totals on the bottom "
    "(raw counts, never normalized); the footer prints n and accuracy.",
    "BIN LAW: the ramp legend names VALUE RANGES, not only the two ends, and "
    "each swatch is the ramp colour of that range's LARGEST value.",
    "DOCUMENT-ORDER LAW: labels render in CSV order; nothing is sorted.",
    "ACCESSIBILITY LAW: svg role=img with non-empty <title> AND <desc> as its "
    "first two children; every cell <g> carries its own <title>; the page ships "
    "a full data table as the screen-reader twin.",
    "TRAP LAW: every page carries the per-class normalization-comparison table "
    "and an imbalance flag (max/min row total >= 10, or any row total < 30).",
    "PRINT LAW: the @media print block is ALWAYS emitted.",
    "ZERO-EXTERNAL-REF LAW: no script, link, src=, @import, url(, xmlns, and no "
    "'http' substring anywhere in the page.",
    "DETERMINISM LAW: same input -> byte-identical HTML and results.json; no "
    "timestamps, no cwd dependence.",
    "RC LAW: 0 rendered / 1 validation, IO or --check drift / 2 usage / 3 empty.",
]

SOURCES = [
    "https://www.bestaiweb.ai/class-imbalance-normalization-traps-and-the-hard-"
    "limits-of-confusion-matrix-analysis/",
    "https://www.geeksforgeeks.org/how-to-normalize-a-confusion-matrix/",
    "https://scikit-learn.org/stable/modules/generated/"
    "sklearn.metrics.confusion_matrix.html",
    "https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html",
]


class CsvViolation(Exception):
    """A `cm:`-prefixed validation break (rc 1)."""


class EmptyMatrix(Exception):
    """Grand total is 0 (rc 3)."""


# --- colour maths ----------------------------------------------------------

def _lin(c: int) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def ramp(t: float) -> str:
    """2-stop sRGB lerp RAMP_LOW -> RAMP_HIGH, monotone in luminance."""
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    out = []
    for i in (0, 2, 4):
        lo = int(RAMP_LOW.lstrip("#")[i:i + 2], 16)
        hi = int(RAMP_HIGH.lstrip("#")[i:i + 2], 16)
        out.append(round(lo + (hi - lo) * t))
    return "#%02x%02x%02x" % tuple(out)


def esc(s: Any) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


# --- parsing ---------------------------------------------------------------

def parse_counts(path: Any) -> Dict[str, Any]:
    """Wide CSV -> {corner, labels, counts, row_labels}. Raises CsvViolation."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.reader(fh) if any(f.strip() for f in r)]
    if not rows:
        raise CsvViolation("cm:empty_file")
    head = rows[0]
    corner = head[0].strip()
    if not corner:
        raise CsvViolation("cm:corner_label_empty")
    labels = [h.strip() for h in head[1:]]
    if any(not x for x in labels):
        raise CsvViolation("cm:empty_predicted_label")
    if len(set(labels)) != len(labels):
        raise CsvViolation("cm:duplicate_predicted_label")
    if not 2 <= len(labels) <= 8:
        raise CsvViolation("cm:label_count_%d" % len(labels))
    counts: List[List[int]] = []
    row_labels: List[str] = []
    for i, r in enumerate(rows[1:], start=2):
        if len(r) != len(head):
            raise CsvViolation("cm:ragged_line_%d" % i)
        name = r[0].strip()
        if not name:
            raise CsvViolation("cm:empty_actual_label_line_%d" % i)
        if name in row_labels:
            raise CsvViolation("cm:duplicate_actual_label_%s" % name)
        row: List[int] = []
        for j, f in enumerate(r[1:], start=1):
            v = f.strip()
            if not v.lstrip("-").isdigit():
                raise CsvViolation("cm:bad_count_line_%d_col_%d" % (i, j))
            n = int(v)
            if n < 0:
                raise CsvViolation("cm:negative_count_line_%d_col_%d" % (i, j))
            row.append(n)
        row_labels.append(name)
        counts.append(row)
    if not row_labels:
        raise CsvViolation("cm:no_data_rows")
    if set(row_labels) != set(labels):
        missing = sorted(set(labels) - set(row_labels))
        extra = sorted(set(row_labels) - set(labels))
        raise CsvViolation("cm:label_set_mismatch_missing_%s_extra_%s"
                           % ("|".join(missing) or "-", "|".join(extra) or "-"))
    return {"corner": corner, "labels": labels, "row_labels": row_labels,
            "counts": counts}


# --- maths -----------------------------------------------------------------

def totals(counts: List[List[int]]) -> Tuple[List[int], List[int], int]:
    row_totals = [sum(r) for r in counts]
    col_totals = [sum(counts[i][j] for i in range(len(counts)))
                  for j in range(len(counts[0]))]
    return row_totals, col_totals, sum(row_totals)


def cell_share(count: int, denom: int, mode: str) -> Optional[float]:
    if mode == "none":
        return None
    if denom == 0:
        return None
    return 100.0 * count / denom


def per_class(counts: List[List[int]], labels: List[str]) -> List[Dict[str, Any]]:
    row_totals, col_totals, _ = totals(counts)
    out = []
    for i, lab in enumerate(labels):
        tp = counts[i][i]
        rt, ct = row_totals[i], col_totals[i]
        recall = (100.0 * tp / rt) if rt else None
        precision = (100.0 * tp / ct) if ct else None
        if recall is None or precision is None or (recall + precision) == 0:
            f1 = None
        else:
            f1 = 2 * recall * precision / (recall + precision)
        out.append({"label": lab, "support": rt, "predicted": ct,
                    "true_positive": tp,
                    "recall_raw": recall, "precision_raw": precision,
                    "f1_raw": f1,
                    "recall": None if recall is None else round(recall, 1),
                    "precision": None if precision is None else round(precision, 1),
                    "f1": None if f1 is None else round(f1, 1)})
    return out


def macro_f1(per_class: List[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    def mean(key: str) -> Optional[float]:
        vals = [c[key + "_raw"] for c in per_class if c[key + "_raw"] is not None]
        return None if not vals else sum(vals) / len(vals)
    return {"recall": mean("recall"), "precision": mean("precision"),
            "f1": mean("f1")}


def trap_flags(row_totals: List[int]) -> Dict[str, Any]:
    nz = [t for t in row_totals if t > 0]
    lo, hi = (min(nz), max(nz)) if nz else (0, 0)
    ratio = (hi / lo) if lo else None
    small = any(t < 30 for t in row_totals)
    flagged = bool(ratio is not None and ratio >= 10.0) or small
    note = EM_DASH
    if flagged:
        why = []
        if ratio is not None and ratio >= 10.0:
            why.append("row totals span %d..%d (x%.1f)" % (lo, hi, ratio))
        if small:
            why.append("a row total is under 30")
        note = ("row shares are noisy: " + "; ".join(why) +
                " — read the raw counts before believing a share.")
    return {"min_row_total": lo, "max_row_total": hi,
            "imbalance_ratio_raw": ratio,
            "imbalance_ratio": None if ratio is None else round(ratio, 1),
            "small_row_flag": small, "flagged": flagged, "note": note}


# --- SVG -------------------------------------------------------------------

def _text(x: float, y: float, s: str, size: int, fill: str,
          weight: str = "normal", anchor: str = "start") -> str:
    return ('<text x="%d" y="%d" font-size="%d" fill="%s" font-weight="%s" '
            'text-anchor="%s" font-family="%s">%s</text>'
            % (x, y, size, fill, weight, anchor, FONT_STACK, esc(s)))


def build_svg(env: Dict[str, Any], mode: str) -> str:
    labels = env["labels"]
    counts = env["counts"]
    n = len(labels)
    grid_w = n * PITCH - GAP
    grid_h = n * PITCH - GAP
    width = LEFT + grid_w + TOTAL_W + 24
    height = TOP + grid_h + TOTAL_H + 132
    out: List[str] = []
    out.append('<svg role="img" aria-label="%s" width="%d" height="%d" '
               'viewBox="0 0 %d %d">'
               % (esc(env["caption"]), width, height, width, height))
    out.append("<title>%s</title>" % esc(env["caption"]))
    out.append("<desc>%s</desc>" % esc(
        "Confusion matrix of %d synthetic tasks over %d classes. Rows are "
        "actual, columns are predicted. Cells are normalized by %s: the "
        "displayed percentage is the share of the %s. Raw counts are printed "
        "in every cell and in the margins. Accuracy %.1f%% (n=%d)."
        % (env["n"], n, mode,
           {"row": "row (per-class recall view)",
            "col": "column (per-class precision view)",
            "total": "the whole matrix",
            "none": "nothing — raw counts only"}[mode],
           env["accuracy"], env["n"])))
    out.append('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>'
               % (width, height, BG))
    # axis titles
    out.append(_text(LEFT + grid_w / 2, 26, env["col_label"], 15, MUTED,
                     "600", "middle"))
    out.append('<text x="18" y="%d" font-size="15" fill="%s" font-weight="600" '
               'font-family="%s" transform="rotate(-90 18 %d)" '
               'text-anchor="middle">%s</text>'
               % (TOP + grid_h / 2, MUTED, FONT_STACK, TOP + grid_h / 2,
                  esc(env["row_label"])))
    # column labels
    for j, lab in enumerate(labels):
        shown = lab if len(lab) <= LABEL_MAX else lab[:LABEL_MAX - 1] + "\u2026"
        cx = LEFT + j * PITCH + CELL / 2
        out.append('<text x="%d" y="%d" font-size="13" fill="%s" '
                   'text-anchor="middle" font-family="%s"><title>%s</title>%s'
                   "</text>" % (cx, TOP - 12, FG, FONT_STACK, esc(lab),
                                esc(shown)))
    # cells
    min_cell_ratio = 99.0
    for i in range(n):
        ry = TOP + i * PITCH
        shown = labels[i] if len(labels[i]) <= LABEL_MAX else \
            labels[i][:LABEL_MAX - 1] + "\u2026"
        out.append('<text x="%d" y="%d" font-size="13" fill="%s" '
                   'text-anchor="end" font-family="%s"><title>%s</title>%s'
                   "</text>" % (LEFT - 10, ry + CELL / 2 + 4, FG, FONT_STACK,
                                esc(labels[i]), esc(shown)))
        for j in range(n):
            c = counts[i][j]
            cell = env["cells"][i * n + j]
            fill = cell["fill"]
            tcol = cell["text"]
            min_cell_ratio = min(min_cell_ratio, cell["ratio_text_vs_cell"])
            rx = LEFT + j * PITCH
            out.append('<g><title>actual %s, predicted %s: %d%s</title>'
                       % (esc(labels[i]), esc(labels[j]), c,
                          "" if cell["share"] is None
                          else " (%s%% of %s)" % (cell["share"], mode)))
            out.append('<rect x="%d" y="%d" width="%d" height="%d" fill="%s" '
                       'stroke="%s" stroke-width="1"/>'
                       % (rx, ry, CELL, CELL, fill, BORDER))
            if i == j:
                out.append('<rect x="%d" y="%d" width="%d" height="%d" '
                           'fill="none" stroke="%s" stroke-width="3"/>'
                           % (rx + 4, ry + 4, CELL - 8, CELL - 8, DIAG))
            out.append('<text x="%d" y="%d" font-size="16" fill="%s" '
                       'font-weight="700" text-anchor="middle" '
                       'font-family="%s">%d</text>'
                       % (rx + CELL / 2, ry + CELL / 2 - 2, tcol, FONT_STACK, c))
            share = EM_DASH if cell["share"] is None else \
                ("%s%%" % cell["share"])
            out.append('<text x="%d" y="%d" font-size="13" fill="%s" '
                       'text-anchor="middle" font-family="%s">%s</text>'
                       % (rx + CELL / 2, ry + CELL / 2 + 18, tcol, FONT_STACK,
                          esc(share)))
            out.append("</g>")
        # row total
        out.append('<text x="%d" y="%d" font-size="13" fill="%s" '
                   'text-anchor="middle" font-family="%s">%d</text>'
                   % (LEFT + grid_w + TOTAL_W / 2, ry + CELL / 2 + 4, MUTED,
                      FONT_STACK, env["row_totals"][i]))
    # column totals
    ty = TOP + grid_h + TOTAL_H / 2 + 5
    for j in range(n):
        out.append('<text x="%d" y="%d" font-size="13" fill="%s" '
                   'text-anchor="middle" font-family="%s">%d</text>'
                   % (LEFT + j * PITCH + CELL / 2, ty, MUTED, FONT_STACK,
                      env["col_totals"][j]))
    out.append(_text(LEFT + grid_w + TOTAL_W / 2, ty, "col", 12, MUTED,
                     "600", "middle"))
    # footer
    fy = TOP + grid_h + TOTAL_H + 24
    out.append(_text(LEFT, fy, "n = %d    accuracy = %.1f%%    macro F1 = %s"
                     % (env["n"], env["accuracy"],
                        EM_DASH if env["macro_f1_raw"] is None
                        else "%.1f%%" % env["macro_f1_raw"]), 13, MUTED))
    # legend: bins + diagonal key
    ly = fy + 26
    out.append(_text(LEFT, ly, "ramp: " + env["legend_caption"], 13, MUTED))
    sw = 46
    bins = env["legend_bins"]
    for k, b in enumerate(bins):
        sx = LEFT + k * (sw + 8)
        out.append('<rect x="%d" y="%d" width="%d" height="14" fill="%s" '
                   'stroke="%s"/>' % (sx, ly + 8, sw, b["fill"], BORDER))
        out.append(_text(sx + sw / 2, ly + 36, b["label"], 11, MUTED,
                         "normal", "middle"))
    dy = ly + 58
    out.append('<rect x="%d" y="%d" width="14" height="14" fill="none" '
               'stroke="%s" stroke-width="3"/>' % (LEFT, dy, DIAG))
    out.append(_text(LEFT + 24, dy + 12,
                     "inset stroke = correct (on the diagonal)", 12, MUTED))
    out.append("</svg>")
    env["_min_cell_ratio"] = min_cell_ratio
    env["_width"] = width
    env["_height"] = height
    return "".join(out)


# --- HTML ------------------------------------------------------------------

CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0b0e14;color:#c9d1d9;
font-family:system-ui,-apple-system,'Segoe UI',Inter,Roboto,'Helvetica Neue',
Arial,sans-serif;font-size:15px;line-height:1.5}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 48px}
h1{font-size:24px;color:#e6edf3;margin:0 0 6px}
.sub{color:#9aa7b4;font-size:13px;margin:0 0 22px}
.card{background:#11151d;border:1px solid #232b38;border-radius:10px;
padding:18px;margin:0 0 22px;overflow-x:auto}
.card h2{font-size:16px;color:#e6edf3;margin:0 0 10px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border:1px solid #2a3342;padding:6px 9px;text-align:right}
th{background:#161c26;color:#e6edf3;text-align:right}
td:first-child,th:first-child{text-align:left}
caption{caption-side:top;text-align:left;color:#9aa7b4;font-size:12px;
padding:0 0 8px}
.flag{border-left:4px solid #f7b955;background:#1a1710;color:#e8d9b5;
padding:10px 14px;border-radius:6px;margin:0 0 22px;font-size:13px}
.laws{background:#0d1117;border:1px solid #232b38;border-radius:10px;
padding:16px 20px}
.laws h2{font-size:15px;color:#e6edf3;margin:0 0 10px}
.laws ol{margin:0;padding-left:20px}
.laws li{margin:0 0 7px;color:#9aa7b4;font-size:13px}
.laws code{color:#c9d1d9}
svg{max-width:100%;height:auto}
@media print{
body{background:#fff;color:#111}
.sub,caption,.laws li,.flag{color:#333}
.card,.laws{background:#fff;border-color:#555}
.card h2,.laws h2,h1{color:#111}
th{background:#eee;color:#111}
th,td{border-color:#555}
.flag{background:#fff;border-left-color:#555;color:#111}
}
"""


def build_html(env: Dict[str, Any], svg: str, mode: str) -> str:
    labels = env["labels"]
    out: List[str] = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width,'
               'initial-scale=1">')
    out.append("<title>%s</title>" % esc(env["caption"]))
    out.append("<style>%s</style></head><body><div class=\"wrap\">" % CSS)
    out.append("<h1>%s</h1>" % esc(env["caption"]))
    out.append('<p class="sub">%s &middot; rows = <b>actual</b>, columns = '
               "<b>predicted</b> &middot; cells normalized by <b>%s</b> &middot;"
               " n = %d &middot; accuracy %.1f%%</p>"
               % (esc(env["source_note"]), mode, env["n"], env["accuracy"]))
    if env["trap"]["flagged"]:
        out.append('<p class="flag">%s</p>' % esc(env["trap"]["note"]))
    out.append('<div class="card"><h2>Normalized confusion matrix (%s)</h2>%s'
               "</div>" % (esc(mode), svg))
    # data table twin
    out.append('<div class="card"><h2>Cell values (screen-reader twin)</h2>')
    out.append("<table><caption>Raw count and the %s-normalized share of every "
               "cell, in CSV order. Margins are raw counts.</caption><thead><tr>"
               % esc(mode))
    out.append("<th>actual \\ predicted</th>")
    for lab in labels:
        out.append("<th>%s</th>" % esc(lab))
    out.append("<th>row total</th></tr></thead><tbody>")
    for i, lab in enumerate(labels):
        out.append("<tr><td>%s</td>" % esc(lab))
        for j in range(len(labels)):
            c = env["cells"][i * len(labels) + j]
            share = EM_DASH if c["share"] is None else "%s%%" % c["share"]
            out.append("<td>%d (%s)</td>" % (c["count"], esc(share)))
        out.append("<td>%d</td></tr>" % env["row_totals"][i])
    out.append("<tr><th>col total</th>")
    for j in range(len(labels)):
        out.append("<td>%d</td>" % env["col_totals"][j])
    out.append("<td>%d</td></tr></tbody></table></div>" % env["n"])
    # per-class metrics
    out.append('<div class="card"><h2>Per-class metrics from the same counts</h2>')
    out.append("<table><caption>Recall = diagonal / row total; precision = "
               "diagonal / column total; F1 = harmonic mean. Both are the same "
               "two normalizations the heatmap can show.</caption><thead><tr>"
               "<th>class</th><th>support</th><th>predicted</th>"
               "<th>recall</th><th>precision</th><th>F1</th></tr></thead><tbody>")
    for c in env["per_class"]:
        def fmt(v: Any) -> str:
            return EM_DASH if v is None else "%.1f%%" % v
        out.append("<tr><td>%s</td><td>%d</td><td>%d</td><td>%s</td>"
                   "<td>%s</td><td>%s</td></tr>"
                   % (esc(c["label"]), c["support"], c["predicted"],
                      fmt(c["recall"]), fmt(c["precision"]), fmt(c["f1"])))
    out.append("<tr><th>macro</th><th>%d</th><th>%d</th><th>%s</th>"
               "<th>%s</th><th>%s</th></tr></tbody></table></div>"
               % (env["n"], env["n"],
                  EM_DASH if env["macro_recall_raw"] is None
                  else "%.1f%%" % env["macro_recall_raw"],
                  EM_DASH if env["macro_precision_raw"] is None
                  else "%.1f%%" % env["macro_precision_raw"],
                  EM_DASH if env["macro_f1_raw"] is None
                  else "%.1f%%" % env["macro_f1_raw"]))
    # normalization comparison (TRAP LAW)
    out.append('<div class="card"><h2>Same counts, four normalizations</h2>')
    out.append("<table><caption>Each class's diagonal cell under every "
               "normalization, so the reader can see which question the "
               "picture answers. Row share = recall view, column share = "
               "precision view, total share = share of the whole.</caption>"
               "<thead><tr><th>class</th><th>count</th><th>row share</th>"
               "<th>column share</th><th>total share</th></tr></thead>"
               "<tbody>")
    for c in env["per_class"]:
        rt = c["support"]
        ct = c["predicted"]
        tot = env["n"]
        out.append("<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td>"
                   "<td>%s</td></tr>"
                   % (esc(c["label"]), c["true_positive"],
                      EM_DASH if not rt
                      else "%.1f%%" % (100.0 * c["true_positive"] / rt),
                      EM_DASH if not ct
                      else "%.1f%%" % (100.0 * c["true_positive"] / ct),
                      EM_DASH if not tot
                      else "%.1f%%" % (100.0 * c["true_positive"] / tot)))
    out.append("</tbody></table></div>")
    # laws + disclosure
    out.append('<div class="laws"><h2>Read this before the numbers</h2><ol>')
    for li in (
        "<li><b>Normalized by what?</b> This page is normalized by <code>%s</code>. "
        "The same counts under row, column, total or raw normalization answer "
        "different questions — the comparison table above shows all four for "
        "every class.</li>" % esc(mode),
        "<li>Every cell prints its <b>raw count</b> as well as the share, so "
        "colour is never the only channel and a normalized picture can always "
        "be checked against the counts.</li>",
        "<li>Row and column <b>totals</b> in the margins are raw counts, never "
        "normalized, so a reader can recompute any share by hand.</li>",
        "<li>A zero-total row or column shows <code>%s</code>, never "
        "<code>0.0%%</code> — an empty class has no share, it has no evidence."
        "</li>" % EM_DASH,
        "<li>Class labels stay in <b>CSV order</b>; nothing is sorted, so the "
        "picture matches the input file line for line.</li>",
        "<li>Label colour inside a cell is chosen by measured WCAG contrast "
        "against <b>that cell's fill</b>, and the darkest fill on this ramp "
        "still clears 4.5:1 — the ramp ceiling is measured, not eyeballed.</li>",
        "<li>Scope limit, disclosed rather than fudged: counts are "
        "<b>synthetic</b>, and there is no confidence threshold, no "
        "probabilistic label and no per-class sample weighting here. A "
        "soft-label or thresholded eval needs a different input.</li>",
        "<li>Zero external references: no script, no CDN, no webfont. The "
        "<code>@media print</code> block is always present, so the page is "
        "paper-ready without a flag.</li>",
    ):
        out.append(li)
    out.append("</ol></div>")
    out.append("</div></body></html>")
    return "".join(out)


# --- orchestration ---------------------------------------------------------

def legend_bins(mode: str, cells: List[Dict[str, Any]],
                max_count: int) -> List[Dict[str, Any]]:
    """Bins over the DISPLAYED value; each swatch = the ramp colour of its top."""
    vals = [c["display"] for c in cells]
    lo, hi = min(vals), max(vals)
    if hi <= lo:
        return [{"label": _fmt_val(lo, mode), "fill": ramp(_norm(lo, mode, max_count))}]
    span = hi - lo
    k = (min(LEGEND_BINS, max(2, int(span) + 1)) if mode == "none"
         else LEGEND_BINS)
    step = span / k
    out = []
    for i in range(k):
        a = lo + i * step
        b = lo + (i + 1) * step
        out.append({"label": "%s\u2013%s" % (_fmt_val(a, mode), _fmt_val(b, mode)),
                    "fill": ramp(_norm(b, mode, max_count))})
    return out


def _norm(v: float, mode: str, max_count: int) -> float:
    """Displayed value -> the ramp coordinate in [0, 1]."""
    if mode == "none":
        return (v / max_count) if max_count else 0.0
    return v / 100.0


def _fmt_val(v: float, mode: str) -> str:
    if mode == "none":
        return "%d" % round(v)
    return "%.1f%%" % v


def build_env(parsed: Dict[str, Any], mode: str, title: Optional[str],
              source: str) -> Dict[str, Any]:
    labels = parsed["labels"]
    counts = parsed["counts"]
    row_totals, col_totals, n = totals(counts)
    if n == 0:
        raise EmptyMatrix("cm:empty_matrix")
    max_count = max(max(r) for r in counts)
    cells: List[Dict[str, Any]] = []
    for i in range(len(labels)):
        for j in range(len(labels)):
            denom = {"row": row_totals[i], "col": col_totals[j],
                     "total": n, "none": 0}[mode]
            c = counts[i][j]
            share = cell_share(c, denom, mode)
            if mode == "none":
                display = float(c)
                t = (c / max_count) if max_count else 0.0
            else:
                display = share if share is not None else 0.0
                t = display / 100.0
            fill = ramp(t)
            best = max((TEXT_LIGHT, TEXT_DARK),
                       key=lambda cand: contrast(cand, fill))
            cells.append({"r": i, "c": j, "count": c,
                          "share": None if share is None else round(share, 1),
                          "share_raw": share,
                          "display": display,
                          "fill": fill, "text": best,
                          "ratio_text_vs_cell": round(contrast(best, fill), 3),
                          "ratio_text_vs_bg": round(contrast(best, BG), 3)})
    trace = sum(counts[i][i] for i in range(len(labels)))
    accuracy = 100.0 * trace / n
    pc = per_class(counts, labels)
    mac = macro_f1(pc)
    env: Dict[str, Any] = {
        "schema": SCHEMA,
        "source": source,
        "title": title or "Confusion matrix: actual vs predicted",
        "caption": title or "Confusion matrix: actual vs predicted "
                            "(normalized by %s)" % mode,
        "source_note": "synthetic eval counts, %s" % source,
        "row_label": parsed["corner"] or "actual",
        "col_label": "predicted",
        "normalize": mode,
        "n": n,
        "labels": labels,
        "row_labels": parsed["row_labels"],
        "counts": counts,
        "row_totals": row_totals,
        "col_totals": col_totals,
        "max_cell": max(max(r) for r in counts),
        "trace": trace,
        "accuracy_raw": accuracy,
        "accuracy": round(accuracy, 1),
        "cells": cells,
        "per_class": pc,
        "macro_recall_raw": mac["recall"],
        "macro_precision_raw": mac["precision"],
        "macro_f1_raw": mac["f1"],
        "trap": trap_flags(row_totals),
        "contrast": {
            "min_ratio_text_vs_cell": min(c["ratio_text_vs_cell"] for c in cells),
            "min_ratio_text_vs_bg": min(c["ratio_text_vs_bg"] for c in cells),
            "border_vs_bg": round(contrast(BORDER, BG), 3),
            "ramp_high_vs_bg": round(contrast(RAMP_HIGH, BG), 3),
        },
        "laws": LAWS,
        "sources": SOURCES,
    }
    env["legend_caption"] = (
        {"row": "share of the row (recall view), % per bin",
         "col": "share of the column (precision view), % per bin",
         "total": "share of the whole matrix, % per bin",
         "none": "raw count per bin"}[mode])
    env["legend_bins"] = legend_bins(mode, cells, max_count)
    return env


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="csv_confusion_matrix_heatmap_html.py",
        description="Wide confusion-count CSV -> normalized accessible "
                    "dark-theme inline-SVG confusion matrix in a printable "
                    "HTML page (zero external CDN, pure stdlib).")
    ap.add_argument("csv_file", type=str)
    ap.add_argument("--out", type=str, default=None,
                    help="write the HTML here instead of stdout")
    ap.add_argument("--results", type=str, default=None,
                    help="write the results.json envelope here")
    ap.add_argument("--normalize", choices=MODES, default="row",
                    help="normalization mode (default row)")
    ap.add_argument("--title", type=str, default=None)
    ap.add_argument("--check", type=str, default=None,
                    help="compare a committed HTML byte-for-byte")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope instead of the HTML")
    args = ap.parse_args(argv)
    try:
        parsed = parse_counts(args.csv_file)
        env = build_env(parsed, args.normalize, args.title, args.csv_file)
    except CsvViolation as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except EmptyMatrix as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except OSError as exc:
        print("cm:io %s" % exc, file=sys.stderr)
        return 1
    svg = build_svg(env, args.normalize)
    page = build_html(env, svg, args.normalize)
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(page)
            if args.results:
                with open(args.results, "w", encoding="utf-8") as fh:
                    json.dump({k: v for k, v in env.items()
                               if not k.startswith("_")}, fh, indent=1,
                              ensure_ascii=False)
                    fh.write("\n")
        except OSError as exc:
            print("cm:io %s" % exc, file=sys.stderr)
            return 1
    if args.check is not None:
        try:
            with open(args.check, encoding="utf-8") as fh:
                committed = fh.read()
        except OSError as exc:
            print("cm:io %s" % exc, file=sys.stderr)
            return 1
        if committed != page:
            print("cm:check_drift", file=sys.stderr)
            return 1
        print("cm:check_ok %d bytes" % len(page.encode("utf-8")))
        return 0
    if args.json:
        print(json.dumps({k: v for k, v in env.items()
                          if not k.startswith("_")}, indent=1,
                         ensure_ascii=False))
        return 0
    if args.out:
        print("wrote %s (%d bytes), mode=%s, n=%d, accuracy=%.1f%%, "
              "min cell contrast %.3f:1"
              % (args.out, len(page.encode("utf-8")), args.normalize, env["n"],
                 env["accuracy"], env["contrast"]["min_ratio_text_vs_cell"]))
        return 0
    sys.stdout.write(page)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())