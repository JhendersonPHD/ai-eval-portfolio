#!/usr/bin/env python3
"""confusion_svg_cli.py — accessible high-contrast confusion-matrix heatmap SVG.

Wave 524 deliverable (mm2_visual_media_qa, strict L3). Pure stdlib, zero deps,
zero network, read-only on the input.

WHAT THIS TOOL OWNS (collision map vs the incumbent confusion renderers):
  * `confusion_matrix_svg.py` (W57) — continuous 2-stop lerp; a mid-ramp fill
    can land in the dead band (COLOUR LADDER below) where NEITHER a light nor
    a dark text colour reaches 4.5:1; dark theme only; no re-verification.
  * `svg_confusion_matrix.py`, `eval_confusion_svg_cli.py` — minimal renderers,
    no measured per-cell contrast, no census, no gates.
  * `csv_confusion_matrix_heatmap_html.py` — CSV in, HTML out; no per-cell
    contrast guarantee, no published-artifact drift check.
This tool owns the combination none of them has:
  (1) a QUANTISED luminance-ladder ramp that provably skips the AA dead band,
      with the label colour of every cell MEASURED against that cell's fill;
  (2) light AND dark themes sharing the same ladder arithmetic;
  (3) normalisation modes row|col|total driving the colour scale while the
      RAW COUNT is always printed (colour is never the only channel);
  (4) per-class precision/recall/F1 + accuracy + balanced accuracy + macro F1
      derived with exact Fractions and published in --json;
  (5) an embedded gzip+base64 CENSUS so a published SVG can be re-verified
      (--check published.svg against a fresh input) — semantic drift
      detection, not byte equality;
  (6) rc-differentiated outcomes: gate -> rc 1, contract -> rc 2, empty -> 3,
      contrast-ladder violation -> rc 4 (nothing written).

Input shapes (all accepted):
  {"labels":[str,...], "counts"|"matrix": [[int,...],...]}  N x N, rows=actual
  {"predictions":[{"true"|"actual"|"label"|"gold": s,
                   "pred"|"predicted"|"output"|"model": s}, ...]}
  [[int,...], ...]                                           bare square matrix
  (path positional or '-' stdin; .json/.txt both fine)

COLOUR LADDER (the anti-dead-band law). For a fill of relative luminance L,
white ink reaches 4.5:1 only while L <= 0.1833, and the near-black ink
(#0d1117, L=0.00548) only while L >= 0.1996. Fills with
0.1833 < L < 0.1996 are the dead band: NO text colour passes. A continuous
lerp crosses it. The ramp here is 8 stops whose fill luminance is
0.7*L_target + 0.3*L_accent (a fixed 30 % tint toward the accent hue), with
dark-theme targets (0.006, 0.05, 0.10, 0.16, 0.24, 0.34, 0.48, 0.64) — fills
0.0565 .. 0.5004, straddling the band at 0.1644 / 0.2204 and never entering
it. The per-cell ink is still MEASURED at render time; if any stop ever
violates --min-contrast the tool refuses to write anything (rc 4).

Exit codes: 0 ok | 1 --min-accuracy gate failed | 2 input/contract/protected/
flag errors | 3 empty matrix (grand total 0) | 4 contrast floor violated.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import os
import re
import sys
from fractions import Fraction
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/confusion-svg/v1"
VERSION = "1.0.0"
CENSUS_TAG = "census:v1"
MIN_LABELS, MAX_LABELS = 2, 12
LABEL_MAX = 14
MODES = ("row", "col", "total")
THEMES = ("dark", "light")
DEFAULT_MIN_CONTRAST = 4.5

PROTECTED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                   "/mnt/backup", "koopa:/mnt/backup")

# ---------------------------------------------------------------- palette
DARK_BG = "#0d1117"
LIGHT_BG = "#ffffff"
DARK_TEXT = "#c9d1d9"        # axis/footer ink on dark bg
LIGHT_TEXT = "#24292f"       # axis/footer ink on light bg
TEXT_DARK = "#0d1117"        # candidate cell ink (dark)
TEXT_LIGHT = "#ffffff"       # candidate cell ink (white)
DARK_BORDER = "#6e7681"
LIGHT_BORDER = "#57606a"
DARK_DIAG = "#e6edf3"
LIGHT_DIAG = "#0d1117"
ACCENT = (0.0137, 0.1589, 0.8148)   # linear-light channels of #1f6feb
TINT = 0.30
DARK_TARGETS = (0.006, 0.05, 0.10, 0.16, 0.24, 0.34, 0.48, 0.64)
LIGHT_TARGETS = (0.94, 0.80, 0.62, 0.40, 0.15, 0.08, 0.04, 0.006)
DEAD_BAND = (0.1833, 0.1996)        # no ink passes AA inside this band

# geometry
CELL = 64
LEFT = 130
TOP = 110
TOT = 56
FOOTER = 92


class InputError(ValueError):
    pass


class EmptyMatrix(Exception):
    pass


class ContrastError(Exception):
    pass


# ---------------------------------------------------------------- colour math
def srgb_to_linear(c8: float) -> float:
    c = c8 / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(v: float) -> int:
    v = max(0.0, min(1.0, v))
    c = 1.055 * (v ** (1.0 / 2.4)) - 0.055 if v > 0.0031308 else 12.92 * v
    return round(max(0.0, min(1.0, c)) * 255)


def hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise InputError(f"not a hex colour: {h!r}")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def rel_lum(h: str) -> float:
    r, g, b = hex_to_rgb(h)
    return (0.2126 * srgb_to_linear(float(r)) + 0.7152 * srgb_to_linear(float(g))
            + 0.0722 * srgb_to_linear(float(b)))


def contrast_ratio(a: str, b: str) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def tinted_gray(target_lum: float) -> str:
    """Gray at the given linear luminance, blended TINT toward ACCENT."""
    lin = [lum * (1.0 - TINT) + a * TINT
           for lum, a in zip((target_lum,) * 3, ACCENT)]
    return "#%02x%02x%02x" % tuple(linear_to_srgb(v) for v in lin)


def build_ramp(targets: Sequence[float]) -> List[str]:
    return [tinted_gray(t) for t in targets]


RAMP_DARK = build_ramp(DARK_TARGETS)
RAMP_LIGHT = build_ramp(LIGHT_TARGETS)


def ramp_for(theme: str) -> List[str]:
    return RAMP_DARK if theme == "dark" else RAMP_LIGHT


def pick_text_color(fill: str, bg: str) -> Tuple[str, float]:
    """Whichever ink has the higher ratio against the CELL FILL. When the two
    candidates are within 0.5 of each other, break the tie by contrast
    against the page background. Returns (ink, ratio-against-fill)."""
    rl, rd = contrast_ratio(TEXT_LIGHT, fill), contrast_ratio(TEXT_DARK, fill)
    if abs(rl - rd) < 0.5:
        if contrast_ratio(TEXT_LIGHT, bg) >= contrast_ratio(TEXT_DARK, bg):
            return TEXT_LIGHT, rl
        return TEXT_DARK, rd
    if rl > rd:
        return TEXT_LIGHT, rl
    return TEXT_DARK, rd


def band_index(t: float, nbands: int) -> int:
    if t <= 0.0:
        return 0
    return min(nbands - 1, int(t * nbands))


def truncate(s: str, limit: int = LABEL_MAX) -> str:
    return s if len(s) <= limit else s[: limit - 1] + "\u2026"


# ---------------------------------------------------------------- ingest
TRUE_KEYS = ("true", "actual", "label", "gold")
PRED_KEYS = ("pred", "predicted", "output", "model")


def _first(row: Dict[str, Any], keys: Sequence[str], what: str, n: int) -> str:
    hits = [k for k in keys if k in row]
    if not hits:
        raise InputError(f"prediction {n}: missing any of {list(keys)}")
    vals = {row[k] for k in hits}
    if len(vals) > 1:
        raise InputError(f"prediction {n}: conflicting {what} keys "
                         f"{hits} hold different values")
    v = row[hits[0]]
    if not isinstance(v, str) or not v.strip():
        raise InputError(f"prediction {n}: {what} must be a non-empty string, "
                         f"got {v!r}")
    return v.strip()


def labels_from_predictions(items: Sequence[Any]
                            ) -> Tuple[List[str], List[List[int]]]:
    labels: List[str] = []
    counts: Dict[Tuple[str, str], int] = {}
    for n, row in enumerate(items, 1):
        if not isinstance(row, dict):
            raise InputError(f"prediction {n}: object required")
        t = _first(row, TRUE_KEYS, "true label", n)
        p = _first(row, PRED_KEYS, "predicted label", n)
        for lab in (t, p):
            if lab not in labels:
                labels.append(lab)
        counts[(t, p)] = counts.get((t, p), 0) + 1
    if not labels:
        raise InputError("no predictions")
    matrix = [[counts.get((t, p), 0) for p in labels] for t in labels]
    return labels, matrix


def _check_counts(matrix: Any, n: int) -> List[List[int]]:
    if not isinstance(matrix, list) or len(matrix) != n:
        raise InputError(f"counts must be a list of exactly {n} rows")
    out: List[List[int]] = []
    for i, row in enumerate(matrix):
        if not isinstance(row, list) or len(row) != n:
            raise InputError(f"counts row {i} must have exactly {n} cells")
        orow: List[int] = []
        for j, v in enumerate(row):
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                raise InputError(f"counts[{i}][{j}] must be a non-negative int "
                                 f"(floats/bools rejected), got {v!r}")
            orow.append(v)
        out.append(orow)
    return out


def _check_labels(labels: Any) -> List[str]:
    if not isinstance(labels, list) or not labels:
        raise InputError("labels must be a non-empty list of strings")
    if not all(isinstance(x, str) and x.strip() for x in labels):
        raise InputError("every label must be a non-empty string")
    labels = [x.strip() for x in labels]
    if len(set(labels)) != len(labels):
        raise InputError("labels must be unique")
    if not (MIN_LABELS <= len(labels) <= MAX_LABELS):
        raise InputError(f"label count must be {MIN_LABELS}..{MAX_LABELS}, "
                         f"got {len(labels)}")
    return labels


def ingest(data: Any) -> Tuple[List[str], List[List[int]]]:
    """Normalise any accepted input shape into (labels, counts)."""
    if isinstance(data, list):
        if data and all(isinstance(r, list) for r in data):
            n = len(data)
            for i, row in enumerate(data):
                if len(row) != n:
                    raise InputError(f"bare matrix is not square: row {i} has "
                                     f"{len(row)} cells, expected {n}")
            _check_counts(data, n)
            if not (MIN_LABELS <= n <= MAX_LABELS):
                raise InputError(f"matrix order must be {MIN_LABELS}.."
                                 f"{MAX_LABELS}, got {n}")
            return [f"c{i}" for i in range(n)], [[int(v) for v in r] for r in data]
        if data and all(isinstance(r, dict) for r in data):
            # bare prediction list without the wrapper object
            labels, matrix = labels_from_predictions(data)
            return _check_labels(labels), matrix
        raise InputError("bare input must be a 2D count matrix or a "
                         "prediction list")
    if not isinstance(data, dict):
        raise InputError("top level must be an object or a list")
    if isinstance(data.get("predictions"), list):
        labels, matrix = labels_from_predictions(data["predictions"])
        return _check_labels(labels), matrix
    if "labels" in data:
        labels = _check_labels(data["labels"])
        key = "counts" if "counts" in data else "matrix" if "matrix" in data \
            else None
        if key is None:
            raise InputError("object with 'labels' needs 'counts' or 'matrix'")
        return labels, _check_counts(data[key], len(labels))
    raise InputError("object needs 'labels' + 'counts'/'matrix' or "
                     "'predictions'")


def read_input(arg: str) -> str:
    if arg == "-":
        return sys.stdin.read()
    p = Path(arg)
    if not p.is_file():
        raise InputError(f"input file not found: {arg}")
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise InputError(f"cannot read {arg}: {exc}") from exc


def load_text(text: str) -> Any:
    """Parse the input document; '#' comment lines tolerated before JSON."""
    body = "\n".join(ln for ln in text.splitlines()
                     if not ln.lstrip().startswith("#")).strip()
    if not body:
        raise InputError("empty input")
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise InputError(f"invalid JSON at line {exc.lineno} col {exc.colno}: "
                         f"{exc.msg}") from exc


# ---------------------------------------------------------------- metrics
def metrics(labels: List[str], counts: List[List[int]]) -> Dict[str, Any]:
    n = len(labels)
    total = sum(sum(r) for r in counts)
    if total == 0:
        raise EmptyMatrix("grand total is 0")
    trace = sum(counts[i][i] for i in range(n))
    accuracy = Fraction(trace, total)
    rows = [sum(r) for r in counts]
    cols = [sum(counts[i][j] for i in range(n)) for j in range(n)]
    per_class: List[Dict[str, Any]] = []
    f1s: List[Fraction] = []
    recalls: List[Fraction] = []
    for i in range(n):
        tp = counts[i][i]
        prec = Fraction(tp, cols[i]) if cols[i] else None
        rec = Fraction(tp, rows[i]) if rows[i] else None
        if prec is not None and rec is not None and prec + rec > 0:
            f1: Fraction = 2 * prec * rec / (prec + rec)
        else:
            f1 = Fraction(0)
        per_class.append({
            "label": labels[i],
            "support": rows[i],
            "predicted": cols[i],
            "true_positive": tp,
            "false_positive": cols[i] - tp,
            "false_negative": rows[i] - tp,
            "precision": float(prec) if prec is not None else None,
            "recall": float(rec) if rec is not None else None,
            "f1": float(f1),
        })
        f1s.append(f1)
        if rec is not None:
            recalls.append(rec)
    return {
        "n": total,
        "classes": n,
        "accuracy": float(accuracy),
        "accuracy_exact": f"{accuracy.numerator}/{accuracy.denominator}",
        "balanced_accuracy": (float(sum(recalls) / len(recalls))
                              if recalls else 0.0),
        "macro_f1": float(sum(f1s) / n),
        "per_class": per_class,
    }


# ---------------------------------------------------------------- shares
def share_matrix(counts: List[List[int]], mode: str
                 ) -> Tuple[List[List[Optional[Fraction]]],
                            List[List[float]]]:
    n = len(counts)
    total = sum(sum(r) for r in counts)
    rows = [sum(r) for r in counts]
    cols = [sum(counts[i][j] for i in range(n)) for j in range(n)]
    shares: List[List[Optional[Fraction]]] = []
    scale: List[List[float]] = []
    for i in range(n):
        srow: List[Optional[Fraction]] = []
        frow: List[float] = []
        for j in range(n):
            den = rows[i] if mode == "row" else cols[j] if mode == "col" \
                else total
            if den == 0:
                srow.append(None)
                frow.append(0.0)
            else:
                f = Fraction(counts[i][j], den)
                srow.append(f)
                frow.append(float(f))
        shares.append(srow)
        scale.append(frow)
    return shares, scale


def fmt_share(f: Optional[Fraction]) -> str:
    if f is None:
        return "\u2014"
    return f"{float(f) * 100:.1f}%"


# ---------------------------------------------------------------- census
def census_encode(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return base64.b64encode(gzip.compress(raw.encode("utf-8"),
                                          9)).decode("ascii")


def census_decode(comment: str) -> Optional[Dict[str, Any]]:
    m = re.search(r"census:v1\s+([A-Za-z0-9+/=]+)", comment)
    if not m:
        return None
    try:
        raw = gzip.decompress(base64.b64decode(m.group(1), validate=True))
        obj = json.loads(raw.decode("utf-8"))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def make_census(labels: List[str], counts: List[List[int]], meta: Dict[str, Any]
                ) -> Dict[str, Any]:
    return {
        "labels": labels,
        "counts": counts,
        "total": sum(sum(r) for r in counts),
        "trace": sum(counts[i][i] for i in range(len(labels))),
        "meta": meta,
    }


def census_sha(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- render
def render_svg(labels: List[str], counts: List[List[int]], *, title: str,
               mode: str, theme: str, min_contrast: float,
               row_label: str = "actual", col_label: str = "predicted",
               ) -> Tuple[str, Dict[str, Any]]:
    """Return (svg_text, report). Raises ContrastError before any output if a
    floor breaks; the census is embedded as the last comment."""
    n = len(labels)
    rows = [sum(r) for r in counts]
    cols = [sum(counts[i][j] for i in range(n)) for j in range(n)]
    total = sum(rows)
    if total == 0:
        raise EmptyMatrix("grand total is 0")
    shares, scale = share_matrix(counts, mode)
    max_share = max((s for row in scale for s in row), default=0.0)
    ramp = ramp_for(theme)
    bg = DARK_BG if theme == "dark" else LIGHT_BG
    fg = DARK_TEXT if theme == "dark" else LIGHT_TEXT
    border = DARK_BORDER if theme == "dark" else LIGHT_BORDER
    diag = DARK_DIAG if theme == "dark" else LIGHT_DIAG

    fills: List[List[str]] = []
    cells: List[Dict[str, Any]] = []
    min_ratio = float("inf")
    for i in range(n):
        frow: List[str] = []
        for j in range(n):
            t = (scale[i][j] / max_share) if max_share > 0 else 0.0
            fill = ramp[band_index(t, len(ramp))]
            ink, ratio = pick_text_color(fill, bg)
            if ratio < min_ratio:
                min_ratio = ratio
            frow.append(fill)
            cells.append({"r": i, "c": j, "count": counts[i][j],
                          "share": fmt_share(shares[i][j]), "fill": fill,
                          "ink": ink, "ratio": round(ratio, 3)})
        fills.append(frow)
    if min_ratio < min_contrast:
        raise ContrastError(
            f"cell ink contrast {min_ratio:.3f}:1 below floor {min_contrast}")
    diag_ratio = contrast_ratio(diag, bg)
    border_ratio = contrast_ratio(border, bg)
    fg_ratio = contrast_ratio(fg, bg)
    if diag_ratio < 3.0 or border_ratio < 3.0:
        raise ContrastError(
            f"chrome contrast diag={diag_ratio:.2f} border={border_ratio:.2f} "
            "below the 3.0 SC 1.4.11 floor")
    if fg_ratio < min_contrast:
        raise ContrastError(
            f"axis ink {fg} on {bg} is {fg_ratio:.2f}:1 below floor")

    m = metrics(labels, counts)
    width = LEFT + n * CELL + TOT
    height = TOP + n * CELL + TOT + FOOTER
    acc_txt = f"{m['accuracy'] * 100:.1f}%"

    L: List[str] = []
    L.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
             f'height="{height}" viewBox="0 0 {width} {height}" role="img" '
             f'aria-labelledby="cm-ttl cm-dsc">')
    L.append(f'<title id="cm-ttl">{escape(title)}</title>')
    L.append(
        f'<desc id="cm-dsc">Confusion matrix heatmap, {n} classes. Rows are '
        f'{escape(row_label)}, columns are {escape(col_label)}; diagonal cells '
        f'are correct and carry a thicker border. Every cell prints its raw '
        f'count and its {escape(mode)}-normalised share, so colour is never the '
        f'only channel. n={total}, accuracy={acc_txt}, macro F1='
        f'{m["macro_f1"] * 100:.1f}%. Theme {theme}. Minimum measured cell '
        f'label contrast {min_ratio:.2f}:1 against the cell fill.</desc>')
    L.append(f'<rect width="{width}" height="{height}" fill="{bg}"/>')
    L.append(f'<text x="{LEFT}" y="26" font-size="16" font-weight="700" '
             f'fill="{fg}">{escape(title)}</text>')
    L.append(f'<text x="{LEFT - 8}" y="{TOP - 10}" text-anchor="end" '
             f'font-size="12" font-style="italic" fill="{fg}">'
             f'{escape(row_label)} \u2193</text>')
    L.append(f'<text x="{LEFT}" y="{TOP - 34}" font-size="12" '
             f'font-style="italic" fill="{fg}">{escape(col_label)} \u2192</text>')
    for j, lab in enumerate(labels):
        x = LEFT + j * CELL + CELL // 2
        L.append(f'<text x="{x}" y="{TOP - 10}" text-anchor="middle" '
                 f'font-size="12" fill="{fg}">{escape(truncate(lab))}</text>')
    for i, lab in enumerate(labels):
        y = TOP + i * CELL + CELL // 2 + 4
        L.append(f'<text x="{LEFT - 10}" y="{y}" text-anchor="end" '
                 f'font-size="12" fill="{fg}">{escape(truncate(lab))}</text>')

    for i in range(n):
        for j in range(n):
            x = LEFT + j * CELL
            y = TOP + i * CELL
            cnt = counts[i][j]
            fill, cell = fills[i][j], cells[i * n + j]
            ink = cell["ink"]
            ttl = (f'gold {escape(labels[i])} predicted as '
                   f'{escape(labels[j])}: {cnt}')
            stroke = border
            sw = 1
            if i == j:
                stroke, sw = diag, 3
            L.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" '
                     f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}">'
                     f'<title>{ttl}</title></rect>')
            tc = ink
            L.append(f'<text x="{x + CELL // 2}" y="{y + 26}" '
                     f'text-anchor="middle" font-size="15" font-weight="700" '
                     f'fill="{tc}">{cnt}</text>')
            L.append(f'<text x="{x + CELL // 2}" y="{y + 46}" '
                     f'text-anchor="middle" font-size="11" '
                     f'fill="{tc}">{cell["share"]}</text>')
    # margins: row totals right, col totals bottom
    for i in range(n):
        y = TOP + i * CELL + CELL // 2 + 4
        L.append(f'<text x="{LEFT + n * CELL + 10}" y="{y}" font-size="12" '
                 f'fill="{fg}">{rows[i]}</text>')
    for j in range(n):
        x = LEFT + j * CELL + CELL // 2
        y = TOP + n * CELL + 18
        L.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-size="12" '
                 f'fill="{fg}">{cols[j]}</text>')
    L.append(f'<text x="{LEFT + n * CELL + 10}" y="{TOP + n * CELL + 18}" '
             f'font-size="12" font-weight="700" fill="{fg}">{total}</text>')

    # legend
    ly = TOP + n * CELL + TOT + 16
    L.append(f'<text x="{LEFT}" y="{ly}" font-size="11" fill="{fg}">fill = '
             f'{escape(mode)}-normalised share (0 \u2192 {max_share * 100:.1f}%'
             f'); count printed in every cell; thick border = correct cell;'
             f' \u2014 = empty denominator.</text>')
    L.append(f'<text x="{LEFT}" y="{ly + 18}" font-size="11" fill="{fg}">'
             f'n={total}  accuracy={acc_txt}  balanced acc='
             f'{m["balanced_accuracy"] * 100:.1f}%  macro F1='
             f'{m["macro_f1"] * 100:.1f}%  min ink/fill contrast '
             f'{min_ratio:.2f}:1</text>')

    meta = {"mode": mode, "theme": theme, "title": title,
            "row_label": row_label, "col_label": col_label,
            "accuracy": m["accuracy_exact"], "macro_f1": m["macro_f1"],
            "balanced_accuracy": m["balanced_accuracy"],
            "floor": round(float(min_contrast), 3),
            "min_contrast": round(min_ratio - 0.005, 3),
            "fg_contrast": round(fg_ratio, 3), "tool": SCHEMA}
    cen = make_census(labels, counts, meta)
    L.append(f'<!-- {CENSUS_TAG} {census_encode(cen)} -->')
    L.append("</svg>")
    report = {
        "cells": cells,
        "min_cell_contrast": round(min_ratio, 3),
        "diagonal_contrast": round(diag_ratio, 3),
        "border_contrast": round(border_ratio, 3),
        "metrics": m,
        "ramp": ramp,
        "census_sha": census_sha(cen),
        "width": width,
        "height": height,
    }
    return "\n".join(L) + "\n", report


# ---------------------------------------------------------------- guards
def is_protected(path: str | Path) -> bool:
    s = str(path)
    if s.startswith("koopa:"):
        norm = s.rstrip("/")
    else:
        # normpath after resolve: resolve() keeps '..' when the parent is
        # missing, so '/tmp/x/../../Probate/f' would otherwise survive and
        # sneak past the prefix check
        norm = os.path.normpath(
            str(Path(s).expanduser().absolute().resolve()))
    for root in PROTECTED_ROOTS:
        if str(root).startswith("koopa:"):
            r = str(root).rstrip("/")
        else:
            r = os.path.normpath(str(Path(str(root)).expanduser().absolute()
                                     .resolve()))
        if norm == r or norm.startswith(r + "/"):
            return True
    return False


def require_writable(path: str | Path) -> Path:
    if is_protected(path):
        raise InputError(f"refusing to write to a protected archive: {path}")
    return Path(str(path))


# ---------------------------------------------------------------- markdown
def markdown_report(labels: List[str], counts: List[List[int]],
                    report: Dict[str, Any], mode: str) -> str:
    m = report["metrics"]
    n = len(labels)
    rows = [sum(r) for r in counts]
    cols = [sum(counts[i][j] for i in range(n)) for j in range(n)]
    shares, _ = share_matrix(counts, mode)
    L: List[str] = []
    L.append("| actual \\ predicted | " + " | ".join(escape(l) for l in labels)
             + " | total |")
    L.append("|" + "---|" * (n + 2))
    for i, lab in enumerate(labels):
        cells = []
        for j in range(n):
            sh = fmt_share(shares[i][j])
            mark = "**" if i == j else ""
            cells.append(f"{mark}{counts[i][j]} ({sh}){mark}")
        L.append(f"| {escape(lab)} | " + " | ".join(cells) + f" | {rows[i]} |")
    L.append("| **predicted total** | " +
             " | ".join(str(c) for c in cols) + f" | {sum(rows)} |")
    L.append("")
    L.append(f"accuracy {m['accuracy'] * 100:.1f}% ({m['accuracy_exact']}), "
             f"balanced accuracy {m['balanced_accuracy'] * 100:.1f}%, macro F1 "
             f"{m['macro_f1'] * 100:.1f}%. Minimum measured cell label contrast "
             f"{report['min_cell_contrast']:.2f}:1; diagonal marker "
             f"{report['diagonal_contrast']:.2f}:1 vs page; grid border "
             f"{report['border_contrast']:.2f}:1 vs page.")
    L.append("")
    L.append("| class | support | precision | recall | F1 |")
    L.append("|---|---|---|---|---|")
    for pc in m["per_class"]:
        pr = "\u2014" if pc["precision"] is None else f'{pc["precision"]:.3f}'
        rc = "\u2014" if pc["recall"] is None else f'{pc["recall"]:.3f}'
        L.append(f'| {escape(pc["label"])} | {pc["support"]} | {pr} | {rc} '
                 f'| {pc["f1"]:.3f} |')
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- check
def check_svg(svg_path: str, doc: Any, input_path: str, *, mode: str,
              theme: str) -> Tuple[int, List[str]]:
    """Re-verify a published SVG against a fresh input document."""
    sp = Path(svg_path)
    if not sp.is_file():
        return 2, [f"SVG not found: {svg_path}"]
    text = sp.read_text(encoding="utf-8", errors="replace")
    cen = census_decode(text)
    if cen is None:
        return 2, [f"no decodable {CENSUS_TAG} block in {svg_path}"]
    labels, counts = ingest(doc)
    cur = make_census(labels, counts, {})
    problems: List[str] = []
    if cen.get("labels") != cur["labels"]:
        problems.append(f"labels differ: chart {cen.get('labels')!r} != "
                        f"input {cur['labels']!r}")
    if cen.get("counts") != cur["counts"]:
        problems.append("counts differ: chart "
                        f"{_sha_rows(cen.get('counts'))} != input "
                        f"{_sha_rows(cur['counts'])}")
    if cen.get("total") != cur["total"]:
        problems.append(f"total differ: chart {cen.get('total')} != "
                        f"input {cur['total']}")
    meta = cen.get("meta") or {}
    if mode and meta.get("mode") != mode:
        problems.append(f"normalisation differs: chart {meta.get('mode')!r} "
                        f"!= requested {mode!r}")
    if theme and meta.get("theme") != theme:
        problems.append(f"theme differs: chart {meta.get('theme')!r} != "
                        f"requested {theme!r}")
    try:
        _, report = render_svg(cur["labels"], cur["counts"],
                               title=str(meta.get("title") or "check"),
                               mode=meta.get("mode") or "row",
                               theme=meta.get("theme") or "dark",
                               min_contrast=float(meta.get("floor")
                                                  or DEFAULT_MIN_CONTRAST))
        m = report["metrics"]
        if meta.get("accuracy") and m["accuracy_exact"] != meta["accuracy"]:
            problems.append(f"accuracy differs: chart {meta['accuracy']} != "
                            f"input {m['accuracy_exact']}")
        if abs(float(meta.get("macro_f1", m["macro_f1"])) - m["macro_f1"]) > 1e-9:
            problems.append("macro F1 differs between chart census and input")
        mc = float(meta.get("min_contrast", report["min_cell_contrast"]))
        if mc < DEFAULT_MIN_CONTRAST:
            problems.append(f"chart census records min contrast {mc} below "
                            f"{DEFAULT_MIN_CONTRAST}")
    except ContrastError as exc:
        problems.append(f"chart fails its own ladder now: {exc}")
    except EmptyMatrix:
        problems.append("input is empty; the published chart cannot be "
                        "re-derived")
    if problems:
        return 2, [f"DRIFT {svg_path} vs {input_path}"] + problems
    return 0, [f"OK {svg_path}: census matches {input_path} "
               f"(n={cur['total']}, {len(cur['labels'])} classes, "
               f"sha {census_sha(cur)[:8]})"]


def _sha_rows(counts: Any) -> str:
    try:
        return census_sha({"counts": counts})[:8]
    except Exception:
        return "unreadable"


# ---------------------------------------------------------------- demo
def demo_document() -> Dict[str, Any]:
    return {
        "title": "RAG answer-class triage (demo)",
        "labels": ["supported", "unsupported", "contradicted"],
        "counts": [[412, 31, 7],
                   [58, 203, 44],
                   [11, 26, 291]],
    }


# ---------------------------------------------------------------- cli
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="confusion_svg_cli.py",
        description="Accessible high-contrast confusion-matrix heatmap SVG "
                    "(strict L3, stdlib only).")
    ap.add_argument("input", nargs="?",
                    help="counts JSON (labels+counts/matrix, or predictions) "
                         "or '-' for stdin")
    ap.add_argument("--out", help="write the SVG here")
    ap.add_argument("--json", action="store_true",
                    help="machine envelope to stdout (or --out-json)")
    ap.add_argument("--out-json", help="write the JSON envelope here")
    ap.add_argument("--markdown", action="store_true",
                    help="also print a Markdown confusion table")
    ap.add_argument("--mode", choices=MODES, default="row",
                    help="share normalisation driving the colour ladder "
                         "(default row)")
    ap.add_argument("--theme", choices=THEMES, default="dark")
    ap.add_argument("--title", default=None)
    ap.add_argument("--row-label", default="actual")
    ap.add_argument("--col-label", default="predicted")
    ap.add_argument("--min-contrast", type=float,
                    default=DEFAULT_MIN_CONTRAST,
                    help="WCAG floor for cell ink vs cell fill (default 4.5)")
    ap.add_argument("--min-accuracy", type=float, default=None,
                    help="gate: exit 1 when accuracy is below this fraction")
    ap.add_argument("--check", nargs="?", const="", default=None,
                    metavar="SVG",
                    help="re-verify a published SVG (defaults to the --out/"
                         "--input SVG path) against INPUT's census; drift -> "
                         "rc 2")
    ap.add_argument("--demo", action="store_true",
                    help="render the built-in demo matrix")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.version:
        print(json.dumps({"schema": SCHEMA, "version": VERSION,
                          "ramp": RAMP_DARK}))
        return 0
    try:
        return run(args, ap)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except EmptyMatrix as exc:
        print(f"error: empty matrix: {exc}", file=sys.stderr)
        return 3
    except ContrastError as exc:
        print(f"error: contrast: {exc}", file=sys.stderr)
        return 4


def run(args: argparse.Namespace, ap: argparse.Namespace) -> int:
    # ---- check mode: published SVG vs fresh input
    if args.check is not None:
        if args.demo:
            doc, src = demo_document(), "--demo"
        elif args.input:
            doc, src = load_text(read_input(args.input)), args.input
        else:
            raise InputError("--check needs an input file or --demo")
        svg = args.check or args.out
        if not svg:
            raise InputError("--check needs the SVG path (positional --check "
                             "SVG, or --out)")
        rc, lines = check_svg(svg, doc, src, mode=args.mode, theme=args.theme)
        for ln in lines:
            print(ln) if rc == 0 else print(ln, file=sys.stderr)
        return rc

    # ---- load
    if args.demo:
        doc = demo_document()
    elif args.input:
        doc = load_text(read_input(args.input))
    else:
        raise InputError("need an input file, '-' stdin, or --demo")
    labels, counts = ingest(doc)

    title = args.title
    if title is None:
        title = (doc.get("title") if isinstance(doc, dict) else None) \
            or "Confusion matrix"
    if not isinstance(title, str) or not title.strip():
        raise InputError("title must be a non-empty string")

    svg, report = render_svg(labels, counts, title=title.strip(),
                             mode=args.mode, theme=args.theme,
                             min_contrast=args.min_contrast,
                             row_label=args.row_label,
                             col_label=args.col_label)

    out_path = None
    if args.out:
        out_path = require_writable(args.out)
        if out_path.exists() and args.check is None:
            # a published SVG is re-verified, not silently overwritten, when
            # it carries a census that disagrees with this input
            prior = census_decode(out_path.read_text(encoding="utf-8",
                                                     errors="replace"))
            if prior is not None:
                cur = make_census(labels, counts, {})
                if prior.get("counts") != cur["counts"] or \
                        prior.get("labels") != cur["labels"]:
                    raise InputError(
                        f"{args.out} already embeds a different census; run "
                        "--check first, or write elsewhere")
    if args.out_json:
        require_writable(args.out_json)

    # ---- write SVG last, only after every fallible step succeeded
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(svg, encoding="utf-8")
        if not args.quiet and not args.json:
            print(f"wrote {out_path} ({len(svg)} bytes, "
                  f"{report['width']}x{report['height']})")
    elif not args.json and not args.markdown:
        # no --out and no --json: the SVG itself is stdout (sibling contract)
        sys.stdout.write(svg)

    envelope = {
        "schema": SCHEMA,
        "version": VERSION,
        "title": title.strip(),
        "mode": args.mode,
        "theme": args.theme,
        "labels": labels,
        "counts": counts,
        "metrics": report["metrics"],
        "min_cell_contrast": report["min_cell_contrast"],
        "diagonal_contrast": report["diagonal_contrast"],
        "border_contrast": report["border_contrast"],
        "ramp": report["ramp"],
        "geometry": {"width": report["width"], "height": report["height"],
                     "cell": CELL},
        "census_sha": report["census_sha"],
        "svg_bytes": len(svg),
        "svg_path": str(out_path) if out_path else None,
    }
    if args.json:
        blob = json.dumps(envelope, indent=2, sort_keys=True)
        if args.out_json:
            p = require_writable(args.out_json)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(blob + "\n", encoding="utf-8")
            if not args.quiet:
                print(f"wrote {p}")
        else:
            print(blob)
    elif args.out_json:
        raise InputError("--out-json needs --json")
    if args.markdown and not args.json:
        print(markdown_report(labels, counts, report, args.mode))
    elif args.markdown and args.json and args.out_json:
        Path(str(require_writable(args.out_json)
                 )).with_suffix(".md").write_text(
            markdown_report(labels, counts, report, args.mode),
            encoding="utf-8")

    if args.min_accuracy is not None:
        if not (0.0 <= args.min_accuracy <= 1.0):
            raise InputError("--min-accuracy must be a fraction 0..1")
        if report["metrics"]["accuracy"] < args.min_accuracy:
            if not args.quiet:
                print(f"GATE FAILED accuracy "
                      f"{report['metrics']['accuracy']:.4f} < "
                      f"{args.min_accuracy:.4f}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
