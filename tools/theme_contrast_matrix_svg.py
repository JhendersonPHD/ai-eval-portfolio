#!/usr/bin/env python3
"""Theme contrast matrix SVG CLI (JSON -> SVG + results.json).

Standalone, stdlib-only, offline, deterministic: reads a synthetic theme
palette (named hex colours) and renders the WCAG 2.2 contrast-RATIO MATRIX
— every ordered colour pair fg x bg — as an accessible dark-theme SVG grid
with per-cell ratio text, AA / AAA / large-text badges, and a results.json
envelope. Zero external references in the output (no CDN, no http/https).

Accepted input schema (``l3-portfolio/theme-contrast-matrix/v1``)::

    {
      "title":  "...",            # optional, defaults below
      "colors": [
        {"name": "bg",   "hex": "#0d1b2a"},
        {"name": "fg",   "hex": "#e6edf3"},
        ...
      ]
    }

``colors`` order is the matrix row/column order (FIRST-APPEARANCE law, no
hash-order dependence). Hex accepts 3- or 6-digit ``#rgb`` / ``#rrggbb``;
alpha channels, names other than hex, and bad lengths are violations
(fail-closed: an unjudgeable colour is a defect, never a silent pass).

WCAG maths (identical to scripts/check_contrast_pairs.py):
  relative luminance L: each sRGB channel linearised with the 0.04045
  breakpoint, then L = 0.2126 R + 0.7152 G + 0.0722 B;
  contrast ratio = (L_lighter + 0.05) / (L_darker + 0.05).
  Threshold comparison uses the UNROUNDED ratio (SC 1.4.3: "computed values
  should not be rounded"). Badges per cell (fg on bg):
    AAA       ratio >= 7.0
    AA        ratio >= 4.5
    LARGE-AA  ratio >= 3.0   (SC 1.4.3 large text)
    NONE      below 3.0
  The diagonal (fg == bg) is a valid matrix cell: ratio 1.0, badge NONE.

Laws (pinned by test_theme_contrast_matrix_pins.py):
  - SYMMETRY law: ratio(a,b) == ratio(b,a) for every pair (luminance is
    order-independent by construction; pinned, not assumed).
  - UNROUNDED-THRESHOLD law: 4.4999:1 fails AA, 7.0 passes AAA.
  - DIRECT-LABEL law: every cell prints its ratio as visible text; badge is
    never the only channel (colour-blind safe).
  - BADGE law: exactly one badge chip per cell; chip text is the literal
    AA / AAA / LARGE-AA / NONE.
  - SELF-CONTRAST law: the dark panel (#0d1b2a) and its panel text (#e6edf3)
    are themselves judged and must pass AA (4.5:1) — an accessible
    accessibility chart cannot fail its own law.
  - ACCESSIBILITY law: svg role="img" + complete aria-label summary,
    <title> + <desc>, per-cell <title> tooltip, row/column header text.
  - ZERO-EXTERNAL law: no "http://" or "https://" anywhere in the output.
  - Determinism: no wall-clock field; rows keep input order; violations
    sorted by (kind, name); re-running on the same input is byte-identical.
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.

Schema of the results.json envelope: ``l3-portfolio/theme-contrast-results/v1``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA_RESULTS = "l3-portfolio/theme-contrast-results/v1"

# Dark-theme panel palette (also the SELF-CONTRAST law subject).
PANEL_BG = "#0d1b2a"
PANEL_FG = "#e6edf3"
PANEL_MUTED = "#8fa3b8"
PANEL_RULE = "#24405c"
CELL_EDGE = "#1b3350"

# Badge chip colours (AA green / AAA cyan / large amber / none red-grey).
BADGE_COLOURS = {
    "AAA": "#3ddad7",
    "AA": "#7ee787",
    "LARGE-AA": "#ff9e00",
    "NONE": "#f07178",
}

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

DEFAULT_TITLE = "Theme WCAG contrast matrix"
DEFAULT_DESC = (
    "A square matrix of every ordered colour pair (foreground x background). "
    "Each cell shows the WCAG 2.2 contrast ratio as text and the highest "
    "badge the pair earns: AAA (>= 7.0), AA (>= 4.5), LARGE-AA (>= 3.0) "
    "or NONE (< 3.0)."
)


# --------------------------------------------------------------------------
# WCAG maths
# --------------------------------------------------------------------------

def parse_hex(value: str) -> tuple[int, int, int] | None:
    """Return (r, g, b) 0-255 ints for a #rgb/#rrggbb hex, else None."""
    if not isinstance(value, str) or not HEX_RE.match(value.strip()):
        return None
    h = value.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    """WCAG 2.2 relative luminance (0.04045 breakpoint, Rec. 709 weights)."""
    def lin(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    """Unrounded WCAG contrast ratio between two RGB triples."""
    la, lb = relative_luminance(a), relative_luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def badge_for(ratio: float) -> str:
    if ratio >= 7.0:
        return "AAA"
    if ratio >= 4.5:
        return "AA"
    if ratio >= 3.0:
        return "LARGE-AA"
    return "NONE"


def fmt_ratio(ratio: float) -> str:
    return f"{ratio:.2f}:1"


def ratio_of_hex(a: str, b: str) -> float:
    """contrast_ratio of two hex strings (both MUST parse; internal use)."""
    ra, rb = parse_hex(a), parse_hex(b)
    assert ra is not None and rb is not None, "hex constants must parse"
    return contrast_ratio(ra, rb)


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

def load_palette(doc: object) -> tuple[list[dict], list[dict]]:
    """Return (colors, violations). colours: [{"name","hex","rgb"}]."""
    colors: list[dict] = []
    violations: list[dict] = []
    seen: set[str] = set()
    if not isinstance(doc, dict):
        return [], [{"kind": "bad_document", "name": "-",
                     "detail": "top-level JSON must be an object"}]
    raw = doc.get("colors")
    if not isinstance(raw, list) or not raw:
        return [], [{"kind": "bad_colors", "name": "-",
                     "detail": "colors must be a non-empty list"}]
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            violations.append({"kind": "bad_record", "name": f"colors[{i}]",
                               "detail": "entry is not an object"})
            continue
        name = entry.get("name")
        hexv = entry.get("hex")
        if not isinstance(name, str) or not name.strip():
            violations.append({"kind": "bad_name", "name": f"colors[{i}]",
                               "detail": "name must be a non-empty string"})
            continue
        name = name.strip()
        if name in seen:
            violations.append({"kind": "duplicate_name", "name": name,
                               "detail": "colour name appears twice; FIRST wins"})
            continue
        hexv = hexv if isinstance(hexv, str) else ""
        rgb = parse_hex(hexv)
        if rgb is None:
            violations.append({"kind": "bad_hex", "name": name,
                               "detail": f"unparsable hex {hexv!r}"})
            continue
        seen.add(name)
        colors.append({"name": name, "hex": hexv.strip().lower(), "rgb": rgb})
    return colors, violations


# --------------------------------------------------------------------------
# Matrix + SVG rendering
# --------------------------------------------------------------------------

def build_matrix(colors: list[dict]) -> list[list[dict]]:
    """cells[row][col] = {"fg","bg","fg_name","bg_name","ratio","badge"}."""
    return [
        [{"fg": c["rgb"], "bg": d["rgb"], "fg_name": c["name"],
          "bg_name": d["name"],
          "ratio": contrast_ratio(c["rgb"], d["rgb"]),
          "badge": badge_for(contrast_ratio(c["rgb"], d["rgb"]))}
         for d in colors]
        for c in colors
    ]


def _xml_escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def render_svg(colors: list[dict], cells: list[list[dict]], title: str) -> str:
    n = len(colors)
    # Layout constants.
    cell_w, cell_h = 104, 52
    head_h = 46          # column header band
    label_w = 148        # row label band
    pad = 24
    w = label_w + n * cell_w + pad * 2
    h = pad * 2 + 40 + head_h + n * cell_h + 56  # +56 title/footer bands
    x0 = pad + label_w
    y0 = pad + 40 + head_h

    aa = sum(1 for row in cells for c in row if c["badge"] == "AA")
    aaa = sum(1 for row in cells for c in row if c["badge"] == "AAA")
    large = sum(1 for row in cells for c in row if c["badge"] == "LARGE-AA")
    none = sum(1 for row in cells for c in row if c["badge"] == "NONE")
    summary = (f"{title}: {n} x {n} contrast matrix. "
               f"{aaa} AAA, {aa} AA, {large} large-text AA, {none} below AA.")

    out: list[str] = []
    add = out.append
    add('<?xml version="1.0" encoding="UTF-8"?>')
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="{_xml_escape(summary)}" '
        'font-family="DejaVu Sans, Verdana, sans-serif">')
    add(f"<title>{_xml_escape(title)}</title>")
    add(f"<desc>{_xml_escape(DEFAULT_DESC)}</desc>")
    # Panel.
    add(f'<rect x="0" y="0" width="{w}" height="{h}" fill="{PANEL_BG}" '
        f'rx="10"/>')
    # Title band.
    add(f'<text x="{pad}" y="{pad + 20}" font-size="20" font-weight="bold" '
        f'fill="{PANEL_FG}">{_xml_escape(title)}</text>')
    add(f'<text x="{pad}" y="{pad + 34}" font-size="11" '
        f'fill="{PANEL_MUTED}">foreground (rows) x background (columns) — '
        f'WCAG 2.2 contrast ratio, unrounded thresholds</text>')

    # Column headers.
    for j, d in enumerate(colors):
        cx = x0 + j * cell_w + cell_w / 2
        add(f'<text x="{cx:.1f}" y="{y0 - 14}" font-size="12" '
            f'text-anchor="middle" fill="{PANEL_FG}">'
            f'{_xml_escape(d["name"])}</text>')
        add(f'<rect x="{x0 + j * cell_w + cell_w / 2 - 16:.1f}" '
            f'y="{y0 - 11}" width="32" height="6" rx="2" '
            f'fill="{d["hex"]}"/>')

    # Cells.
    for i, row in enumerate(cells):
        ry = y0 + i * cell_h
        cy = ry + cell_h / 2
        # Row header.
        add(f'<text x="{pad + 118}" y="{cy + 4:.1f}" font-size="12" '
            f'text-anchor="end" fill="{PANEL_FG}">'
            f'{_xml_escape(colors[i]["name"])}</text>')
        add(f'<rect x="{pad + 122}" y="{cy - 7:.1f}" width="14" height="14" '
            f'rx="3" fill="{colors[i]["hex"]}"/>')
        for j, c in enumerate(row):
            cx = x0 + j * cell_w
            cell_top = ry + 4
            cell_bot = ry + cell_h - 4
            # Swatch: bg fill, fg text.
            add(f'<rect x="{cx + 2}" y="{cell_top}" width="{cell_w - 4}" '
                f'height="{cell_bot - cell_top}" rx="6" fill="{c["bg_hex"]}" '
                f'stroke="{CELL_EDGE}" stroke-width="1">'
                f'<title>{c["fg_name"]} on {c["bg_name"]}: '
                f'{fmt_ratio(c["ratio"])}, {c["badge"]}</title></rect>')
            # Ratio text in the FOREGROUND colour (direct label law).
            add(f'<text x="{cx + cell_w / 2:.1f}" y="{cell_top + 21:.1f}" '
                f'font-size="14" font-weight="bold" text-anchor="middle" '
                f'fill="{colors[i]["hex"]}">{fmt_ratio(c["ratio"])}</text>')
            # Badge chip (literal text, never colour-only).
            badge = c["badge"]
            bw, bh = 58, 14
            bx = cx + (cell_w - bw) / 2
            by = cell_top + 27
            add(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw}" height="{bh}" '
                f'rx="4" fill="none" stroke="{BADGE_COLOURS[badge]}" '
                f'stroke-width="1.5"/>')
            add(f'<text x="{cx + cell_w / 2:.1f}" y="{by + 10.5:.1f}" '
                f'font-size="10" text-anchor="middle" '
                f'fill="{BADGE_COLOURS[badge]}">{badge}</text>')

    # Footer band.
    fy = y0 + n * cell_h + 30
    add(f'<text x="{pad}" y="{fy}" font-size="11" fill="{PANEL_MUTED}">'
        f'AAA {aaa} · AA {aa} · LARGE-AA {large} · NONE {none} — of '
        f'{n * n} cells · badge = highest threshold earned (7.0 / 4.5 / 3.0, '
        f'unrounded)</text>')
    add("</svg>")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------
# Results envelope
# --------------------------------------------------------------------------

def build_results(colors: list[dict], cells: list[list[dict]], title: str,
                  violations: list[dict]) -> dict:
    matrix = [
        [{"fg": c["fg_name"], "bg": c["bg_name"], "ratio": round(c["ratio"], 4),
          "badge": c["badge"]} for c in row]
        for row in cells
    ]
    counts = {"AAA": 0, "AA": 0, "LARGE-AA": 0, "NONE": 0}
    for row in cells:
        for c in row:
            counts[c["badge"]] += 1
    return {
        "schema": SCHEMA_RESULTS,
        "title": title,
        "self_contrast": {
            "panel_bg": PANEL_BG, "panel_fg": PANEL_FG,
            "ratio": round(ratio_of_hex(PANEL_BG, PANEL_FG), 4),
            "badge": badge_for(ratio_of_hex(PANEL_BG, PANEL_FG)),
        },
        "colors": [{"name": c["name"], "hex": c["hex"]} for c in colors],
        "matrix": matrix,
        "badge_counts": counts,
        "violations": violations,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render a theme palette's WCAG contrast matrix as an "
                    "accessible dark-theme SVG.")
    ap.add_argument("--input", required=True, type=Path,
                    help="theme JSON (l3-portfolio/theme-contrast-matrix/v1)")
    ap.add_argument("--out-svg", required=True, type=Path,
                    help="destination SVG path")
    ap.add_argument("--out-json", type=Path, default=None,
                    help="optional results.json envelope destination")
    ap.add_argument("--title", default=None, help="chart title override")
    args = ap.parse_args(argv)

    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"error: input not found: {args.input}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: malformed JSON: {exc}", file=sys.stderr)
        return 1

    colors, violations = load_palette(doc)
    if not colors:
        for v in sorted(violations, key=lambda v: (v["kind"], v["name"])):
            print(f"{v['kind']}: {v['name']} — {v['detail']}", file=sys.stderr)
        return 2

    title = (args.title if args.title else
             doc.get("title") if isinstance(doc.get("title"), str) else
             DEFAULT_TITLE)
    cells = build_matrix(colors)
    svg = render_svg_with_colors(colors, cells, title)
    results = build_results(colors, cells, title, violations)

    try:
        args.out_svg.parent.mkdir(parents=True, exist_ok=True)
        args.out_svg.write_text(svg, encoding="utf-8")
        if args.out_json is not None:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(
                json.dumps(results, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"error: IO: {exc}", file=sys.stderr)
        return 1

    if violations:
        for v in sorted(violations, key=lambda v: (v["kind"], v["name"])):
            print(f"{v['kind']}: {v['name']} — {v['detail']}", file=sys.stderr)
        return 2
    return 0


def render_svg_with_colors(colors: list[dict], cells: list[list[dict]],
                           title: str) -> str:
    """Attach bg_hex per cell, then render."""
    for row in cells:
        for c in row:
            c["bg_hex"] = next(d["hex"] for d in colors
                               if d["name"] == c["bg_name"])
    return render_svg(colors, cells, title)


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())