#!/usr/bin/env python3
"""Wave 189 (2026-12-21) - accessible dark-theme eval ERROR-TAXONOMY TREEMAP SVG CLI.

Reads a synthetic error-category JSON (schema `l3-portfolio/error-taxonomy/v1`)
and writes a squarified treemap as a dark-theme SVG, a dark HTML page around
it, and a measurement envelope - offline, stdlib only, no CDN, no browser.

    python3 tools/error_taxonomy_treemap.py --out runs/error-taxonomy-treemap
    python3 tools/error_taxonomy_treemap.py --check runs/error-taxonomy-treemap
    python3 tools/error_taxonomy_treemap.py --json

Why a treemap and not another bar chart: an eval error taxonomy is a
PART-OF-WHOLE quantity. A stacked bar says "category X is 26% of failures";
a treemap says the same thing AND shows which sub-failures are big enough to
act on, because area is the only channel that survives a glance. The bar
sibling (`pass_rate_bars.py`) still owns the rate-over-a-target question; this
tool owns the composition question.

THE LAWS (each one pinned in test_error_taxonomy_treemap.py)

  * ORDER LAW - categories are ranked by count DESCENDING, ties broken by name
    ASCENDING. The ranking is therefore a property of the DATA, never of the
    input file's ordering: shuffling `categories` in the JSON cannot move a
    single tile. This is what makes the chart reproducible and the
    `--check` sha256 stable.

  * AREA LAW - a tile's LAYOUT CELL area is proportional to its count. For a
    top-level category, cell_area / plot_area == count / total; for a child,
    cell_area / content_area == count / parent_total. Pinned as a ratio identity
    (not as pixel equality) so it survives a geometry change. The gap-inset DRAW
    rect is never the numerator: a fixed gap eats a perimeter-dependent slice of
    every tile, so an inset area is not proportional to a count.

  * PARTITION LAW - the top-level cells tile the plot exactly, so
    sum(cell_area) == plot_area. No area is silently invented or dropped.

  * SHARE LAW - a tile's share is count / total, derived from the same integer
    as its area. Shares sum to 1.0 within 1e-9. There is no second source of
    truth for a percentage: the number printed on the tile and the number in
    the envelope are the same division.

  * CONTENT-RECT LAW - a category that HAS children reserves a fixed-height
    header band (BAND_H) for its own name; its children tile the rect MINUS
    that band. A category WITHOUT children is a single leaf and reserves
    nothing. The band is a constant, so the child area law is measured against
    a rect that is itself a documented function of the category rect.

  * CONTAINMENT LAW - every child rect lies inside its category's content
    rect, and every category rect lies inside the plot rect. No tile escapes
    its parent, which is the visual claim that makes nesting legible.

  * NON-OVERLAP LAW - within one level, no two sibling rects overlap by more
    than a rounding epsilon. Squarified layout is exact-area, so an overlap
    means the recursion lost a remainder.

  * CONTRAST LAW - measured, not eyeballed. Every tile FILL is held to
    SC 1.4.3 (>= 4.5:1 against the label colour TEXT_LIGHT) and to a
    luminance ceiling of 0.1577 above which TEXT_LIGHT would drop under 4.5:1;
    every tile STROKE is held to SC 1.4.11 (>= 3.0:1 against the page
    background), because the stroke - not the fill - is what separates two
    adjacent tiles of similar value. The palette in PALETTE below was
    DERIVED by lightening each fill until the stroke law passed, and
    `analyse()` re-measures every pair and raises rather than trusting the
    table. Formulas per the sibling `confusion_matrix_svg.py` and
    `scripts/check_svg_contrast.py` A4 gate:
    CR = (L_lighter + 0.05) / (L_darker + 0.05), L = 0.2126 R + 0.7152 G +
    0.0722 B over LINEARISED sRGB channels (0.04045 breakpoint), per
    <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>.

  * COLOUR-IS-NOT-THE-ONLY-CHANNEL LAW - every tile that is large enough to
    hold text carries its NAME, its COUNT and its SHARE as text. A tile too
    small for its label draws NOTHING inside it rather than a truncated
    overlap, and is still named by its `<title>` and by the ranked legend.
    Colour therefore never carries information the text does not.

  * A1/A2/A3 LAWS - the root `<svg>` declares a parseable viewBox (A1) and
    `<title>` + `<desc>` are its FIRST TWO CHILDREN (A2/A3), so a screen
    reader can name the graphic and say what it is before it parses a single
    rectangle. Every tile `<g>` owns its own `<title>`.

  * REFUSAL LAW - rc 0 clean, rc 1 a bad input or a `--check` drift, rc 2
    usage/IO, rc 3 an empty taxonomy (total 0). An empty taxonomy is a
    REFUSAL, not a blank chart: a treemap of nothing reads as "no errors",
    which is a different claim from "nothing was measured".

  * DETERMINISM LAW - no clock, no randomness, no set iteration order
    anywhere. Same input bytes -> byte-identical artefacts, which is what
    makes `--check` a sha256 comparison and not a tolerance comparison.

  * METADATA-FIELDS LAW (wave 59 follow-up AQ, implemented here first) -
    `ARTIFACT_METADATA_FIELDS` names every field the envelope must carry, and
    `--check` verifies that ALL of them are present and non-null in a fresh
    `results.json` in addition to comparing sha256. Wave 59 shipped two
    silent `--out` defects (a NameError that still printed a report, and a
    `--check` that compared a 2-key subset of a 6-key artefact); this is the
    contract that would have caught the second one at the moment it was
    written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/error-taxonomy-treemap/v1"
INPUT_SCHEMA = "l3-portfolio/error-taxonomy/v1"

DEFAULT_INPUT = Path(__file__).resolve().parent / "error_taxonomy_example.json"
DEFAULT_OUT = Path("runs/error-taxonomy-treemap")

REPO_ROOT = Path(__file__).resolve().parent.parent


def relocatable(path: Path) -> str:
    """Repo-root-relative spelling when the path is inside the repo.

    Committed artefacts must not leak the private absolute root (wave-100
    leak pin), and --check sha256 comparison stays exact because both
    sides spell the same input identically. Inputs outside the repo fall
    back to str(path).
    """
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)

SVG_NAME = "treemap.svg"
HTML_NAME = "index.html"
JSON_NAME = "results.json"

# --- Obsidian graphite palette (site/style.css :root + sibling tools) ------
BG = "#0b0f15"          # page backdrop; also the covering <rect> fill
TEXT_LIGHT = "#eef2f8"  # --l-fg, every tile label
TEXT_DARK = "#0b0f15"   # dark-on-light fallback (kept for symmetry with siblings)
MUTED = "#b9c5d8"       # --l-fg-2, subtitle / footer
BORDER = "#5c6e88"      # plot frame, >= 3:1 vs BG
RULE = "#2a3648"        # hairline separators, decorative only
DIAG = "#f7b955"        # --l-am, the top-category accent

FONT_STACK = ("system-ui,-apple-system,'Segoe UI',Inter,Roboto,"
              "'Helvetica Neue',Arial,sans-serif")

AA = 4.5                # SC 1.4.3, text
NON_TEXT = 3.0          # SC 1.4.11, non-text (stroke)
LUM_CEILING = 0.1577    # above this, TEXT_LIGHT cannot hold 4.5:1 (measured)

# (fill, stroke) pairs, DERIVED not eyeballed: each fill passes 4.5:1 against
# TEXT_LIGHT and sits under the luminance ceiling; each stroke was lightened
# from its fill until it passed 3.0:1 against BG. `analyse()` re-measures all
# of them and raises on any break.
PALETTE: Tuple[Tuple[str, str], ...] = (
    ("#1a6f90", "#1a6f90"),   # lum 0.1360, TL/fill 5.02, stroke/BG 3.40
    ("#2f6b3a", "#336e3e"),   # lum 0.1143, TL/fill 5.69, stroke/BG 3.15
    ("#8a5a2a", "#8a5a2a"),   # lum 0.1288, TL/fill 5.23, stroke/BG 3.27
    ("#1f6b5a", "#236e5d"),   # lum 0.1154, TL/fill 5.65, stroke/BG 3.16
    ("#4a6b2f", "#4a6b2f"),   # lum 0.1218, TL/fill 5.44, stroke/BG 3.14
    ("#3a6b5a", "#3a6b5a"),   # lum 0.1215, TL/fill 5.45, stroke/BG 3.14
    ("#6b2f4a", "#835168"),   # lum 0.0565, TL/fill 8.77, stroke/BG 3.06
    ("#3a4a7a", "#53618a"),   # lum 0.0720, TL/fill 7.66, stroke/BG 3.15
    ("#7a2f2f", "#8f5151"),   # lum 0.0638, TL/fill 8.22, stroke/BG 3.17
    ("#5a4a7a", "#695a86"),   # lum 0.0848, TL/fill 6.94, stroke/BG 3.12
    ("#7a4a12", "#835724"),   # lum 0.0908, TL/fill 6.64, stroke/BG 3.07
    ("#2a5a8a", "#366390"),   # lum 0.0964, TL/fill 6.38, stroke/BG 3.06
)

# --- geometry --------------------------------------------------------------
WIDTH = 1180
HEIGHT = 860
PAD_X = 20
TITLE_H = 74            # title + subtitle band
LEGEND_H = 168          # ranked legend block at the bottom
BAND_H = 22             # header band inside a category that HAS children
PLOT_GAP = 3            # gap between sibling tiles
LABEL_MAX = 26          # truncate a tile/category name past this
CHAR_W = 0.62           # conservative text-width heuristic, per font-size unit
MIN_LAB_W = 74          # a tile narrower than this holds no in-tile text
MIN_LAB_H = 34          # a tile shorter than this holds no in-tile text
NAME_FS = 13
COUNT_FS = 17
SHARE_FS = 11
CAT_FS = 13
AXIS_FS = 12
FOOT_FS = 12
LEGEND_FS = 13
LEGEND_SWATCH = 13
EPS = 1e-9


class EmptyTaxonomy(ValueError):
    """Raised when the grand total is 0 (rc 3)."""


# --- colour + contrast (same formulas as the sibling gates) ----------------
def _esc(s: object) -> str:
    """XML-escape text content and attribute values."""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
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


def pick_text(cell_fill: str) -> Tuple[str, float]:
    """Label colour for a fill: whichever candidate holds the higher ratio.

    Every palette fill is dark enough that TEXT_LIGHT wins; the function is
    kept general (and pinned) so a future palette edit cannot silently drop a
    label below 4.5:1.
    """
    best, best_ratio = TEXT_LIGHT, wcag_ratio(TEXT_LIGHT, cell_fill)
    dark_ratio = wcag_ratio(TEXT_DARK, cell_fill)
    if dark_ratio > best_ratio:
        best, best_ratio = TEXT_DARK, dark_ratio
    return best, best_ratio


# --- schema ----------------------------------------------------------------
def _valid_count(v: Any, where: str) -> int:
    if isinstance(v, bool):
        raise ValueError(f"{where}: counts must be plain ints (no bool)")
    if not isinstance(v, int):
        raise ValueError(f"{where}: count must be an int, got {type(v).__name__}")
    if v < 0:
        raise ValueError(f"{where}: count must be non-negative, got {v}")
    return v


def _valid_name(v: Any, where: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"{where}: name must be a non-empty string")
    return v.strip()


def load_doc(path: Path) -> Dict[str, Any]:
    """Read + validate the error-category JSON; ValueError on any law break."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: malformed JSON: {exc}") from exc

    if not isinstance(doc, dict):
        raise ValueError("top level must be an object")
    for key in ("title", "subtitle", "unit_label", "schema"):
        if key in doc and not isinstance(doc[key], str):
            raise ValueError(f"{key} must be a string when present")

    cats = doc.get("categories")
    if not isinstance(cats, list) or not cats:
        raise ValueError("categories must be a non-empty list")

    rows: List[Dict[str, Any]] = []
    seen: set = set()
    for i, c in enumerate(cats):
        where = f"categories[{i}]"
        if not isinstance(c, dict):
            raise ValueError(f"{where} must be an object")
        name = _valid_name(c.get("name"), where)
        if name in seen:
            raise ValueError(f"{where}: duplicate category name {name!r}")
        seen.add(name)
        count = _valid_count(c.get("count"), where)

        children: List[Dict[str, Any]] = []
        kids = c.get("children")
        if kids is not None:
            if not isinstance(kids, list) or not kids:
                raise ValueError(f"{where}: children must be a non-empty list")
            kseen: set = set()
            ksum = 0
            for j, k in enumerate(kids):
                kw = f"{where}.children[{j}]"
                if not isinstance(k, dict):
                    raise ValueError(f"{kw} must be an object")
                kname = _valid_name(k.get("name"), kw)
                if kname in kseen:
                    raise ValueError(f"{kw}: duplicate child name {kname!r}")
                kseen.add(kname)
                kcount = _valid_count(k.get("count"), kw)
                ksum += kcount
                children.append({"name": kname, "count": kcount})
            # CONTENT-RECT LAW: a parent's count IS the sum of its children.
            # Allowing a residual would make the nested area law a lie.
            if ksum != count:
                raise ValueError(
                    f"{where}: children sum to {ksum} but count is {count} - "
                    "a parent's count must equal the sum of its children")
        rows.append({"name": name, "count": count, "children": children})

    total = sum(r["count"] for r in rows)
    if total == 0:
        raise EmptyTaxonomy("grand total is 0 - not a taxonomy")

    n_examples = doc.get("n_examples")
    if n_examples is not None:
        n_examples = _valid_count(n_examples, "n_examples")
        if n_examples != total:
            raise ValueError(
                f"n_examples is {n_examples} but the categories sum to {total}")

    return {
        "schema": doc.get("schema") or INPUT_SCHEMA,
        "title": doc.get("title") or "Eval error taxonomy",
        "subtitle": doc.get("subtitle") or "",
        "unit_label": doc.get("unit_label") or "errors",
        "n_examples": n_examples,
        "categories": rows,
        "input": relocatable(path),
    }


# --- ordering --------------------------------------------------------------
def rank(categories: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """ORDER LAW: count DESC, name ASC. Input order cannot matter."""
    return sorted(categories, key=lambda c: (-c["count"], c["name"]))


# --- squarified treemap layout --------------------------------------------
def _worst(row: Sequence[float], side: float) -> float:
    """Worst aspect ratio if `row` of areas fills a strip of length `side`."""
    total = sum(row)
    if total <= 0.0 or side <= 0.0:
        return math.inf
    thickness = total / side
    if thickness <= 0.0:
        return math.inf
    worst = 0.0
    for a in row:
        if a <= 0.0:
            continue
        length = a / thickness
        worst = max(worst, thickness / length, length / thickness)
    return worst


def squarify(x: float, y: float, w: float, h: float,
             values: Sequence[float]) -> List[Tuple[float, float, float, float]]:
    """Squarified treemap (Bruls, Huizing & van Wijk 2000), stdlib only.

    `values` must be non-negative and sorted DESCENDING. Returns one
    (x, y, w, h) rect per value, in the same order. Area is exact: the sum of
    the returned areas equals w*h whenever sum(values) > 0.
    """
    vals = [float(v) for v in values]
    n = len(vals)
    if n == 0:
        return []
    if w <= 0.0 or h <= 0.0:
        return [(x, y, 0.0, 0.0)] * n
    total = sum(vals)
    if total <= 0.0:
        return [(x, y, 0.0, 0.0)] * n
    if n == 1:
        return [(x, y, w, h)]

    scale = (w * h) / total
    areas = [v * scale for v in vals]

    out: List[Tuple[float, float, float, float]] = []
    cx, cy, cw, ch = x, y, w, h
    i = 0
    while i < n:
        if cw <= 0.0 or ch <= 0.0:
            out.extend((cx, cy, 0.0, 0.0) for _ in range(n - i))
            break
        vertical = cw >= ch          # lay a COLUMN on the left
        side = ch if vertical else cw
        limit = cw if vertical else ch

        row: List[float] = [areas[i]]
        j = i + 1
        while j < n:
            cand = row + [areas[j]]
            thickness = sum(cand) / side
            if thickness > limit + 1e-9:
                break
            if _worst(cand, side) <= _worst(row, side):
                row = cand
                j += 1
            else:
                break

        thickness = sum(row) / side
        if vertical:
            acc = cy
            for a in row:
                seg = a / thickness
                out.append((cx, acc, thickness, seg))
                acc += seg
            cx += thickness
            cw -= thickness
        else:
            acc = cx
            for a in row:
                seg = a / thickness
                out.append((acc, cy, seg, thickness))
                acc += seg
            cy += thickness
            ch -= thickness
        i = j

    return out


# --- analysis --------------------------------------------------------------
def _overlaps(a: Tuple[float, float, float, float],
              b: Tuple[float, float, float, float]) -> float:
    """Overlap AREA of two rects (0.0 when disjoint)."""
    ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return ox * oy if ox > 0.0 and oy > 0.0 else 0.0


def _contains(outer: Tuple[float, float, float, float],
              inner: Tuple[float, float, float, float],
              tol: float = 1e-6) -> bool:
    return (inner[0] >= outer[0] - tol
            and inner[1] >= outer[1] - tol
            and inner[0] + inner[2] <= outer[0] + outer[2] + tol
            and inner[1] + inner[3] <= outer[1] + outer[3] + tol)


def analyse(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Derive ranking, geometry, areas, shares, colours and contrast ratios.

    Raises ValueError if any measured law breaks - the palette is RE-MEASURED
    here rather than trusted.
    """
    cats = rank(doc["categories"])
    total = sum(c["count"] for c in cats)
    if total == 0:
        raise EmptyTaxonomy("grand total is 0 - not a taxonomy")

    plot = (float(PAD_X), float(TITLE_H),
            float(WIDTH - 2 * PAD_X), float(HEIGHT - TITLE_H - LEGEND_H - PAD_X))

    # --- palette law: re-measure every fill/stroke pair --------------------
    for idx, (fill, stroke) in enumerate(PALETTE):
        lum = rel_lum(fill)
        r_fill = wcag_ratio(TEXT_LIGHT, fill)
        r_stroke = wcag_ratio(stroke, BG)
        if lum > LUM_CEILING:
            raise ValueError(f"PALETTE[{idx}] {fill}: luminance {lum:.4f} "
                             f"exceeds the {LUM_CEILING} ceiling")
        if r_fill < AA:
            raise ValueError(f"PALETTE[{idx}] {fill}: {r_fill:.2f}:1 against "
                             f"TEXT_LIGHT is under SC 1.4.3 ({AA}:1)")
        if r_stroke < NON_TEXT:
            raise ValueError(f"PALETTE[{idx}] stroke {stroke}: {r_stroke:.2f}:1 "
                             f"against BG is under SC 1.4.11 ({NON_TEXT}:1)")

    # --- top-level layout --------------------------------------------------
    top_values = [c["count"] for c in cats]
    raw = squarify(plot[0], plot[1], plot[2], plot[3], top_values)

    categories: List[Dict[str, Any]] = []
    leaves: List[Dict[str, Any]] = []
    plot_area = plot[2] * plot[3]

    for idx, (cat, rect) in enumerate(zip(cats, raw)):
        fill, stroke = PALETTE[idx % len(PALETTE)]
        text, r_fill = pick_text(fill)
        r_stroke = wcag_ratio(stroke, BG)
        # `cell` is the LAYOUT rect squarify assigned - the quantity the AREA
        # LAW is pinned against. `rect` is that same cell inset by half the gap
        # on each side so siblings never touch: presentation only, and NEVER the
        # law's numerator, because a gap eats a perimeter-dependent slice of
        # every tile and so an inset area is not proportional to a count.
        rx, ry, rw, rh = (rect[0] + PLOT_GAP / 2.0, rect[1] + PLOT_GAP / 2.0,
                          rect[2] - PLOT_GAP, rect[3] - PLOT_GAP)
        rw, rh = max(0.0, rw), max(0.0, rh)
        cell_area = rect[2] * rect[3]
        share = cat["count"] / total
        cat_row = {
            "rank": idx + 1,
            "name": cat["name"],
            "count": cat["count"],
            "share": share,
            "share_pct": round(share * 100.0, 2),
            "cell": [round(v, 3) for v in rect],
            "rect": [round(v, 3) for v in (rx, ry, rw, rh)],
            "area": round(rw * rh, 3),
            "cell_area": round(cell_area, 3),
            "area_ratio": (cell_area / plot_area) if plot_area else None,
            "fill": fill,
            "stroke": stroke,
            "text": text,
            "ratio_text_vs_fill": round(r_fill, 3),
            "ratio_stroke_vs_bg": round(r_stroke, 3),
            "ratio_text_vs_bg": round(wcag_ratio(text, BG), 3),
            "has_children": bool(cat["children"]),
            "children": [],
        }

        if cat["children"]:
            # CONTENT-RECT LAW: children tile the drawn rect minus the header band.
            band = min(BAND_H, rh)
            content = (rx, ry + band, rw, max(0.0, rh - band))
            cat_row["content_rect"] = [round(v, 3) for v in content]
            cat_row["band_h"] = round(band, 3)
            kvals = [k["count"] for k in cat["children"]]
            ktotal = sum(kvals)
            kraw = squarify(content[0], content[1], content[2], content[3],
                            kvals) if ktotal else []
            # children are ranked by the SAME order law as their parent
            order = sorted(range(len(cat["children"])),
                           key=lambda i: (-cat["children"][i]["count"],
                                          cat["children"][i]["name"]))
            kfill = PALETTE[(idx + 3) % len(PALETTE)]
            content_area = content[2] * content[3]
            for k in order:
                child = cat["children"][k]
                kcell = kraw[k] if k < len(kraw) else (0.0, 0.0, 0.0, 0.0)
                kx, ky = kcell[0] + PLOT_GAP / 2.0, kcell[1] + PLOT_GAP / 2.0
                kw, kh = max(0.0, kcell[2] - PLOT_GAP), max(0.0, kcell[3] - PLOT_GAP)
                kshare = child["count"] / total          # of the WHOLE taxonomy
                leaf = {
                    "rank": f"{idx + 1}.{order.index(k) + 1}",
                    "category": cat["name"],
                    "category_rank": idx + 1,
                    "name": child["name"],
                    "count": child["count"],
                    "share": kshare,
                    "share_pct": round(kshare * 100.0, 2),
                    "share_of_parent": (child["count"] / ktotal) if ktotal else None,
                    "cell": [round(v, 3) for v in kcell],
                    "rect": [round(kx, 3), round(ky, 3), round(kw, 3), round(kh, 3)],
                    "area": round(kw * kh, 3),
                    "cell_area": round(kcell[2] * kcell[3], 3),
                    # a child's law is against ITS PARENT's content rect
                    "area_ratio": ((kcell[2] * kcell[3]) / content_area)
                    if content_area else None,
                    "fill": kfill[0],
                    "stroke": kfill[1],
                    "contained": _contains(content, kcell),
                }
                cat_row["children"].append(leaf)
                leaves.append(leaf)
        else:
            cat_row["content_rect"] = [round(v, 3) for v in (rx, ry, rw, rh)]
            cat_row["band_h"] = 0.0
            leaf = {
                "rank": str(idx + 1),
                "category": None,
                "category_rank": idx + 1,
                "name": cat["name"],
                "count": cat["count"],
                "share": share,
                "share_pct": round(share * 100.0, 2),
                "share_of_parent": 1.0,
                "cell": cat_row["cell"],
                "rect": cat_row["rect"],
                "area": cat_row["area"],
                "cell_area": cat_row["cell_area"],
                "area_ratio": cat_row["area_ratio"],
                "fill": fill,
                "stroke": stroke,
                "contained": _contains(plot, tuple(cat_row["cell"])),
            }
            cat_row["children"].append(leaf)
            leaves.append(leaf)

        categories.append(cat_row)

    # --- law checks: CONTAINMENT, NON-OVERLAP, AREA, SHARE, PARTITION -------
    # Every law is pinned on the LAYOUT cells, never on the inset draw rects:
    # the cells are what squarify partitions, and the gap is presentation.
    worst_overlap = 0.0
    for a in range(len(categories)):
        for b in range(a + 1, len(categories)):
            worst_overlap = max(
                worst_overlap,
                _overlaps(tuple(categories[a]["cell"]),
                          tuple(categories[b]["cell"])))
    inside_content = all(c["contained"] for c in leaves if c["category"])
    inside_plot = all(_contains(plot, tuple(c["cell"])) for c in categories)

    # AREA LAW (top level): cell_area / plot_area == count / total.
    area_err = max((abs(c["area_ratio"] - c["count"] / total)
                    for c in categories), default=0.0)
    # AREA LAW (childless leaf): the same identity as its own category's.
    leaf_area_err = max((abs(c["area_ratio"] - c["count"] / total)
                         for c in leaves if not c["category"]), default=0.0)
    # AREA LAW (nested child): cell_area / content_area == count / parent_total.
    child_area_err = max(
        (abs(c["area_ratio"] - c["share_of_parent"])
         for c in leaves if c["category"] and c["area_ratio"] is not None),
        default=0.0)
    # PARTITION LAW: the top-level cells tile the plot, so their areas sum to it.
    cell_sum = sum(c["cell_area"] for c in categories)
    area_sum_err = abs(cell_sum - plot_area) if plot_area else 0.0
    share_sum = sum(c["share"] for c in categories)
    share_err = abs(share_sum - 1.0)

    for c in categories:
        if c["area_ratio"] is not None and abs(c["area_ratio"] - c["count"] / total) > 1e-6:
            raise ValueError(f"AREA LAW broken for {c['name']!r}: "
                             f"{c['area_ratio']:.6f} != {c['count'] / total:.6f}")
    for c in leaves:
        if c["category"] and c["area_ratio"] is not None:
            if abs(c["area_ratio"] - c["share_of_parent"]) > 1e-6:
                raise ValueError(f"AREA LAW broken for child {c['name']!r}: "
                                 f"{c['area_ratio']:.6f} != {c['share_of_parent']:.6f}")
    if area_sum_err > 1e-3:
        raise ValueError(f"PARTITION LAW broken: cells sum to {cell_sum:.3f} px^2 "
                         f"against a {plot_area:.3f} px^2 plot")
    if not inside_plot:
        raise ValueError("CONTAINMENT LAW broken: a category escapes the plot")
    if not inside_content:
        raise ValueError("CONTAINMENT LAW broken: a child escapes its content rect")
    if worst_overlap > 1e-6:
        raise ValueError(f"NON-OVERLAP LAW broken: worst overlap {worst_overlap:.3f}px^2")
    if share_err > 1e-9:
        raise ValueError(f"SHARE LAW broken: shares sum to {share_sum!r}")

    n_leaves = len(leaves)
    return {
        "schema": SCHEMA,
        "input_schema": doc["schema"],
        "input": doc["input"],
        "title": doc["title"],
        "subtitle": doc["subtitle"],
        "unit_label": doc["unit_label"],
        "n_total": total,
        "n_examples": doc["n_examples"],
        "n_categories": len(categories),
        "n_leaves": n_leaves,
        "n_nested": sum(1 for c in categories if c["has_children"]),
        "order_law": "count DESC, name ASC",
        "plot_rect": [round(v, 3) for v in plot],
        "plot_area": round(plot_area, 3),
        "width": WIDTH,
        "height": HEIGHT,
        "categories": categories,
        "leaves": leaves,
        "top_category": categories[0] if categories else None,
        "largest_leaf": max(leaves, key=lambda c: c["count"]) if leaves else None,
        "smallest_leaf": min(leaves, key=lambda c: c["count"]) if leaves else None,
        "area_ratio_max_error": round(max(area_err, leaf_area_err, child_area_err), 9),
        "area_sum_error": round(area_sum_err, 3),
        "share_sum": round(share_sum, 12),
        "worst_overlap_px2": round(worst_overlap, 6),
        "contrast": {
            "min_ratio_text_vs_fill": min(
                (c["ratio_text_vs_fill"] for c in categories), default=0.0),
            "min_ratio_stroke_vs_bg": min(
                (c["ratio_stroke_vs_bg"] for c in categories), default=0.0),
            "min_ratio_text_vs_bg": min(
                (c["ratio_text_vs_bg"] for c in categories), default=0.0),
            "text_vs_bg": round(wcag_ratio(TEXT_LIGHT, BG), 3),
            "border_vs_bg": round(wcag_ratio(BORDER, BG), 3),
            "aa_threshold": AA,
            "non_text_threshold": NON_TEXT,
            "lum_ceiling": LUM_CEILING,
            "max_palette_lum": round(max(rel_lum(f) for f, _ in PALETTE), 4),
        },
    }


# --- rendering -------------------------------------------------------------
def _trunc(s: str, limit: int = LABEL_MAX) -> str:
    return s if len(s) <= limit else s[: limit - 1] + "\u2026"


def _text_w(s: str, fs: int) -> float:
    return len(s) * CHAR_W * fs


def _tile_label(rect: Sequence[float]) -> bool:
    """COLOUR-IS-NOT-THE-ONLY-CHANNEL: draw text only if it FITS."""
    return rect[2] >= MIN_LAB_W and rect[3] >= MIN_LAB_H


def build_svg(res: Dict[str, Any]) -> str:
    cats = res["categories"]
    out: List[str] = []
    w = out.append
    sub = res["subtitle"] or (
        f"{res['n_total']} {res['unit_label']} across "
        f"{res['n_categories']} categories "
        f"({res['n_nested']} decomposed) - area is proportional to count")

    w(f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
      f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="tm-title tm-desc">')
    # A2 / A3: <title> and <desc> are the FIRST TWO CHILDREN.
    w(f'<title id="tm-title">{_esc(res["title"])}</title>')
    w(f'<desc id="tm-desc">{_esc(sub)}. Squarified treemap: '
      f'{res["n_leaves"]} leaf tiles, area proportional to count, '
      f'ranked {res["order_law"]}. Every tile is named in its own title and '
      f'listed with its count and share in the legend below.</desc>')
    # A1 background: a rect covering the whole viewBox (gate rule 1).
    w(f'<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="{BG}"/>')

    # header
    w(f'<text x="{PAD_X}" y="34" fill="{TEXT_LIGHT}" font-family="{FONT_STACK}" '
      f'font-size="22" font-weight="600">{_esc(res["title"])}</text>')
    w(f'<text x="{PAD_X}" y="56" fill="{MUTED}" font-family="{FONT_STACK}" '
      f'font-size="{AXIS_FS}">{_esc(_trunc(sub, 130))}</text>')

    # plot frame
    px, py, pw, ph = res["plot_rect"]
    w(f'<rect x="{px - 1:.1f}" y="{py - 1:.1f}" width="{pw + 2:.1f}" '
      f'height="{ph + 2:.1f}" fill="none" stroke="{BORDER}" stroke-width="1"/>')

    # --- categories --------------------------------------------------------
    for c in cats:
        rx, ry, rw, rh = c["rect"]
        w(f'<g class="cat" role="button" tabindex="0" '
          f'aria-label="Rank {c["rank"]}: {_esc(c["name"])}, {c["count"]} '
          f'{_esc(res["unit_label"])}, {c["share_pct"]} percent of all errors">')
        w(f'<title>{_esc(c["name"])}: {c["count"]} '
          f'({_esc(c["share_pct"])}% of {res["n_total"]})</title>')
        w(f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{rw:.1f}" height="{rh:.1f}" '
          f'fill="{c["fill"]}" stroke="{c["stroke"]}" stroke-width="1.5"/>')
        if c["has_children"]:
            # the header band carries the category name
            if rh > 14 and rw > _text_w(_trunc(c["name"], 40), CAT_FS) + 12:
                w(f'<text x="{rx + 6:.1f}" y="{ry + 15:.1f}" fill="{TEXT_LIGHT}" '
                  f'font-family="{FONT_STACK}" font-size="{CAT_FS}" '
                  f'font-weight="600">{_esc(_trunc(c["name"], 40))}</text>')
                cnt = f'{c["count"]} / {c["share_pct"]}%'
                if rw > _text_w(cnt, SHARE_FS) + 14:
                    w(f'<text x="{rx + rw - 6:.1f}" y="{ry + 15:.1f}" '
                      f'fill="{TEXT_LIGHT}" font-family="{FONT_STACK}" '
                      f'font-size="{SHARE_FS}" text-anchor="end">'
                      f'{_esc(cnt)}</text>')
        elif _tile_label(c["rect"]):
            w(f'<text x="{rx + rw / 2:.1f}" y="{ry + rh / 2 - 4:.1f}" '
              f'fill="{c["text"]}" font-family="{FONT_STACK}" '
              f'font-size="{NAME_FS}" font-weight="600" text-anchor="middle">'
              f'{_esc(_trunc(c["name"], 22))}</text>')
            w(f'<text x="{rx + rw / 2:.1f}" y="{ry + rh / 2 + 14:.1f}" '
              f'fill="{c["text"]}" font-family="{FONT_STACK}" '
              f'font-size="{COUNT_FS}" font-weight="700" text-anchor="middle">'
              f'{c["count"]}</text>')
            if rh >= MIN_LAB_H + 16:
                w(f'<text x="{rx + rw / 2:.1f}" y="{ry + rh / 2 + 29:.1f}" '
                  f'fill="{c["text"]}" font-family="{FONT_STACK}" '
                  f'font-size="{SHARE_FS}" text-anchor="middle">'
                  f'{_esc(str(c["share_pct"]) + "%")}</text>')
        w('</g>')

    # --- children ----------------------------------------------------------
    for c in cats:
        if not c["has_children"]:
            continue
        for leaf in c["children"]:
            lx, ly, lw, lh = leaf["rect"]
            w(f'<g class="leaf" role="button" tabindex="0" '
              f'aria-label="Rank {leaf["rank"]}: {_esc(c["name"])} / '
              f'{_esc(leaf["name"])}, {leaf["count"]} {_esc(res["unit_label"])}, '
              f'{leaf["share_pct"]} percent of all errors, '
              f'{leaf["share_of_parent"] * 100:.1f} percent of its category">')
            w(f'<title>{_esc(c["name"])} / {_esc(leaf["name"])}: {leaf["count"]} '
              f'({_esc(str(leaf["share_pct"]))}% of all, '
              f'{leaf["share_of_parent"] * 100:.1f}% of category)</title>')
            w(f'<rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" '
              f'height="{lh:.1f}" fill="{leaf["fill"]}" '
              f'stroke="{leaf["stroke"]}" stroke-width="1"/>')
            if _tile_label(leaf["rect"]):
                w(f'<text x="{lx + 5:.1f}" y="{ly + 16:.1f}" '
                  f'fill="{TEXT_LIGHT}" font-family="{FONT_STACK}" '
                  f'font-size="{NAME_FS}" font-weight="600">'
                  f'{_esc(_trunc(leaf["name"], 24))}</text>')
                w(f'<text x="{lx + 5:.1f}" y="{ly + 34:.1f}" '
                  f'fill="{TEXT_LIGHT}" font-family="{FONT_STACK}" '
                  f'font-size="{COUNT_FS}" font-weight="700">{leaf["count"]}</text>')
                if lh >= MIN_LAB_H + 20 and lw >= MIN_LAB_W + 40:
                    w(f'<text x="{lx + 5:.1f}" y="{ly + 49:.1f}" '
                      f'fill="{TEXT_LIGHT}" font-family="{FONT_STACK}" '
                      f'font-size="{SHARE_FS}">'
                      f'{_esc(str(leaf["share_pct"]) + "%")}</text>')
            w('</g>')

    # --- ranked legend (colour is never the only channel) ------------------
    ly0 = py + ph + 22
    w(f'<text x="{PAD_X}" y="{ly0:.1f}" fill="{MUTED}" '
      f'font-family="{FONT_STACK}" font-size="{AXIS_FS}">RANKED LEGEND - '
      f'area order = count order</text>')
    col_w = (WIDTH - 2 * PAD_X) / 2.0
    per_col = math.ceil(len(cats) / 2.0)
    for i, c in enumerate(cats):
        col, row = divmod(i, per_col)
        x = PAD_X + col * col_w
        y = ly0 + 18 + row * 22
        w(f'<rect x="{x:.1f}" y="{y - LEGEND_SWATCH + 2:.1f}" '
          f'width="{LEGEND_SWATCH}" height="{LEGEND_SWATCH}" '
          f'fill="{c["fill"]}" stroke="{c["stroke"]}" stroke-width="1"/>')
        label = (f'{c["rank"]}. {_trunc(c["name"], 24)} - {c["count"]} '
                 f'({_esc(str(c["share_pct"]))}%)')
        w(f'<text x="{x + LEGEND_SWATCH + 7:.1f}" y="{y:.1f}" '
          f'fill="{TEXT_LIGHT}" font-family="{FONT_STACK}" '
          f'font-size="{LEGEND_FS}">{_esc(label)}</text>')

    fy = HEIGHT - 12
    w(f'<text x="{PAD_X}" y="{fy}" fill="{MUTED}" font-family="{FONT_STACK}" '
      f'font-size="{FOOT_FS}">area law: tile area / plot area == count / '
      f'{res["n_total"]} (max error {res["area_ratio_max_error"]:.2e}) - '
      f'contrast law: every fill &gt;= {AA}:1 vs the label colour, every '
      f'stroke &gt;= {NON_TEXT}:1 vs the background, both measured</text>')
    w('</svg>')
    return "\n".join(out) + "\n"


def _table_rows(res: Dict[str, Any]) -> str:
    rows: List[str] = []
    for c in res["categories"]:
        kids = ", ".join(
            f'{k["name"]} {k["count"]} ({k["share_of_parent"] * 100:.0f}%)'
            for k in c["children"]) if c["has_children"] else "-"
        rows.append(
            f'<tr><td>{c["rank"]}</td>'
            f'<td><span class="sw" style="background:{c["fill"]};'
            f'border-color:{c["stroke"]}"></span>{_esc(c["name"])}</td>'
            f'<td class="num">{c["count"]}</td>'
            f'<td class="num">{c["share_pct"]}%</td>'
            f'<td class="num">{c["area"]:.0f}</td>'
            f'<td class="num">{c["ratio_text_vs_fill"]:.2f}:1</td>'
            f'<td>{_esc(kids)}</td></tr>')
    return "\n".join(rows)


def build_html(res: Dict[str, Any], svg: str) -> str:
    cats = res["categories"]
    top = res["top_category"]
    legend = "".join(
        f'<button type="button" class="chip" data-rank="{c["rank"]}" '
        f'style="--fill:{c["fill"]};--stroke:{c["stroke"]}">'
        f'<span class="dot"></span>{_esc(c["name"])} '
        f'<span class="n">{c["count"]}</span> '
        f'<span class="p">{c["share_pct"]}%</span></button>'
        for c in cats)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(res["title"])} - error taxonomy treemap</title>
<style>
:root {{ --bg:{BG}; --fg:{TEXT_LIGHT}; --fg2:{MUTED}; --rule:{RULE}; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--fg);
  font-family:{FONT_STACK}; line-height:1.5; }}
.wrap {{ max-width:1240px; margin:0 auto; padding:20px 16px 48px; }}
h1 {{ font-size:1.5rem; margin:0 0 4px; }}
.sub {{ color:var(--fg2); font-size:.9rem; margin:0 0 18px; }}
.chart {{ overflow-x:auto; border:1px solid var(--rule); border-radius:8px; }}
.chart svg {{ display:block; min-width:1180px; height:auto; }}
h2 {{ font-size:1.05rem; margin:26px 0 8px; color:var(--fg2);
  text-transform:uppercase; letter-spacing:.06em; }}
.tablewrap {{ overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; font-size:.88rem; }}
th, td {{ text-align:left; padding:6px 10px; border-bottom:1px solid var(--rule); }}
th {{ color:var(--fg2); font-weight:600; white-space:nowrap; }}
td.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
.sw {{ display:inline-block; width:12px; height:12px; border-radius:2px;
  border:1px solid; margin-right:7px; vertical-align:-1px; }}
.chips {{ display:flex; flex-wrap:wrap; gap:8px; margin:10px 0 4px; }}
.chip {{ display:inline-flex; align-items:center; gap:7px; cursor:pointer;
  background:transparent; color:var(--fg); border:1px solid var(--stroke);
  border-radius:999px; padding:5px 12px; font:inherit; font-size:.85rem; }}
.chip .dot {{ width:11px; height:11px; border-radius:50%;
  background:var(--fill); border:1px solid var(--stroke); }}
.chip .n {{ font-variant-numeric:tabular-nums; font-weight:700; }}
.chip .p {{ color:var(--fg2); }}
.chip[aria-pressed="true"], .chip:focus-visible {{ outline:2px solid {DIAG};
  outline-offset:2px; }}
#status {{ color:var(--fg2); font-size:.85rem; min-height:1.4em; margin:8px 0 0; }}
.laws {{ font-size:.85rem; color:var(--fg2); }}
.laws code {{ color:var(--fg); }}
footer {{ margin-top:26px; font-size:.8rem; color:var(--fg2);
  border-top:1px solid var(--rule); padding-top:12px; }}
</style>
</head>
<body>
<div class="wrap">
<h1>{_esc(res["title"])}</h1>
<p class="sub">{_esc(res["subtitle"] or str(res["n_total"]) + " " + res["unit_label"] + " across " + str(res["n_categories"]) + " categories, area proportional to count")}</p>

<div class="chart">
{svg}
</div>

<h2>Ranked categories</h2>
<div class="chips" id="chips">
{legend}
</div>
<p id="status" role="status" aria-live="polite">Use the arrow keys to walk the
ranking. Left/Right move between categories, Up/Down jump to the first and
last.</p>

<h2>Measurement table</h2>
<div class="tablewrap">
<table>
<thead><tr><th>#</th><th>Category</th><th>Count</th><th>Share</th>
<th>Area px&sup2;</th><th>Label contrast</th><th>Decomposition</th></tr></thead>
<tbody>
{_table_rows(res)}
</tbody>
</table>
</div>

<h2>Laws this page is pinned to</h2>
<p class="laws">
<b>Area law</b> - tile area / plot area == count / {res["n_total"]}, maximum
deviation <code>{res["area_ratio_max_error"]:.2e}</code>.<br>
<b>Share law</b> - shares sum to <code>{res["share_sum"]:.12f}</code>.<br>
<b>Order law</b> - <code>{res["order_law"]}</code>, so input order cannot move
a tile.<br>
<b>Contrast law</b> - every tile fill is &ge; <code>{AA}:1</code> against the
label colour (measured minimum
<code>{res["contrast"]["min_ratio_text_vs_fill"]:.2f}:1</code>) and every
stroke &ge; <code>{NON_TEXT}:1</code> against the background (measured minimum
<code>{res["contrast"]["min_ratio_stroke_vs_bg"]:.2f}:1</code>).<br>
<b>Colour is not the only channel</b> - every tile that fits carries its name,
count and share as text; a tile too small draws nothing inside it and is still
named by its <code>&lt;title&gt;</code> and by this table.
</p>

<footer>
Generated by <code>tools/error_taxonomy_treemap.py</code> - schema
<code>{res["schema"]}</code>, offline, stdlib only, zero CDN asset,
deterministic. Largest category: <b>{_esc(top["name"]) if top else "-"}</b>
({top["count"] if top else 0} {res["unit_label"]},
{top["share_pct"] if top else 0}%).
</footer>
</div>
<script>
(function () {{
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip'));
  var tiles = Array.prototype.slice.call(document.querySelectorAll('svg g[role="button"]'));
  var status = document.getElementById('status');
  var i = 0;
  function say() {{
    var c = chips[i];
    if (!c) return;
    chips.forEach(function (x, k) {{ x.setAttribute('aria-pressed', k === i ? 'true' : 'false'); }});
    var t = tiles[i];
    if (t) t.focus();
    status.textContent = c.textContent.replace(/\\s+/g, ' ').trim();
  }}
  function move(d) {{ i = (i + d + chips.length) % chips.length; say(); }}
  document.addEventListener('keydown', function (e) {{
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {{ move(1); e.preventDefault(); }}
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {{ move(-1); e.preventDefault(); }}
    else if (e.key === 'Home') {{ i = 0; say(); e.preventDefault(); }}
    else if (e.key === 'End') {{ i = chips.length - 1; say(); e.preventDefault(); }}
  }});
  chips.forEach(function (c, k) {{
    c.addEventListener('click', function () {{ i = k; say(); }});
  }});
  tiles.forEach(function (t, k) {{
    t.addEventListener('focus', function () {{ i = k; say(); }});
  }});
}})();
</script>
</body>
</html>
"""


# --- artefacts -------------------------------------------------------------
ARTIFACT_METADATA_FIELDS: Tuple[str, ...] = (
    "schema", "input_schema", "input", "title", "unit_label",
    "n_total", "n_categories", "n_leaves", "n_nested",
    "order_law", "plot_rect", "plot_area", "width", "height",
    "categories", "leaves", "top_category", "largest_leaf", "smallest_leaf",
    "area_ratio_max_error", "area_sum_error", "share_sum",
    "worst_overlap_px2", "contrast",
)


def build_results(doc: Dict[str, Any]) -> Dict[str, Any]:
    res = analyse(doc)
    missing = [f for f in ARTIFACT_METADATA_FIELDS if f not in res or res[f] is None]
    if missing:
        raise ValueError(f"METADATA-FIELDS LAW: results.json is missing {missing}")
    return res


def render_all(input_path: Path) -> Dict[str, str]:
    doc = load_doc(input_path)
    res = build_results(doc)
    svg = build_svg(res)
    return {
        SVG_NAME: svg,
        HTML_NAME: build_html(res, svg),
        JSON_NAME: json.dumps(res, indent=1, sort_keys=True) + "\n",
    }


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="error_taxonomy_treemap",
        description="Accessible dark-theme eval error-taxonomy treemap SVG "
        "(offline, stdlib only). rc 0 clean / 1 bad input or --check drift / "
        "2 usage / 3 empty taxonomy.",
    )
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                    help=f"error-category JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help=f"output directory (default {DEFAULT_OUT})")
    ap.add_argument("--check", type=Path, default=None, metavar="DIR",
                    help="regenerate into a temp dir and compare sha256 of all "
                         "three artefacts AND every ARTIFACT_METADATA_FIELDS "
                         "entry against DIR; rc 0 match, 1 drift")
    ap.add_argument("--json", action="store_true",
                    help="print the measurement payload, not the file list")
    args = ap.parse_args(argv)
    # REPRODUCIBILITY LAW: the recorded `input` must not depend on the cwd or on
    # how the caller spelled the path, or --check drifts on every re-invocation.
    args.input = args.input.expanduser().resolve()

    try:
        rendered = render_all(args.input)
    except EmptyTaxonomy as exc:
        print(f"empty: {exc}", file=sys.stderr)
        return 3
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.check is not None:
        target = args.check
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "out"
            tmp.mkdir(parents=True)
            for name, text in rendered.items():
                (tmp / name).write_text(text, encoding="utf-8")
            mismatches: List[str] = []
            for name in rendered:
                live, fresh = target / name, tmp / name
                if not live.exists():
                    mismatches.append(f"{name}: missing")
                elif sha256_file(live) != sha256_file(fresh):
                    mismatches.append(f"{name}: sha256 differs")
            # METADATA-FIELDS LAW: --check must compare ALL of them, not a subset.
            fresh_json = tmp / JSON_NAME
            try:
                payload = json.loads(fresh_json.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                mismatches.append(f"{JSON_NAME}: unreadable ({exc})")
                payload = {}
            for field in ARTIFACT_METADATA_FIELDS:
                if field not in payload:
                    mismatches.append(f"{JSON_NAME}: field {field!r} absent")
                elif payload[field] is None:
                    mismatches.append(f"{JSON_NAME}: field {field!r} is null")
            live_json = target / JSON_NAME
            if live_json.exists() and payload:
                try:
                    live_payload = json.loads(live_json.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    live_payload = {}
                for field in ARTIFACT_METADATA_FIELDS:
                    if field in live_payload and live_payload.get(field) != payload.get(field):
                        mismatches.append(f"{JSON_NAME}: field {field!r} differs")
        if mismatches:
            print(json.dumps({"ok": False, "mismatches": mismatches}, indent=1))
            return 1
        print(json.dumps({"ok": True, "compared": sorted(rendered),
                          "metadata_fields": list(ARTIFACT_METADATA_FIELDS),
                          "metadata_fields_checked": len(ARTIFACT_METADATA_FIELDS)},
                         indent=1))
        return 0

    try:
        args.out.mkdir(parents=True, exist_ok=True)
        for name, text in rendered.items():
            (args.out / name).write_text(text, encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        res = build_results(load_doc(args.input))
        print(json.dumps({
            "schema": SCHEMA,
            "input": relocatable(args.input),
            "out": relocatable(args.out),
            "files": {n: len(t.encode("utf-8")) for n, t in rendered.items()},
            "n_total": res["n_total"],
            "n_categories": res["n_categories"],
            "n_leaves": res["n_leaves"],
            "top_category": res["top_category"],
            "largest_leaf": res["largest_leaf"],
            "contrast": res["contrast"],
            "area_ratio_max_error": res["area_ratio_max_error"],
            "share_sum": res["share_sum"],
        }, indent=1, sort_keys=True))
    else:
        print(f"wrote {len(rendered)} artefacts to {args.out}: "
              + ", ".join(sorted(rendered)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())