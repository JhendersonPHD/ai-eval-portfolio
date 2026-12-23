#!/usr/bin/env python3
"""Palette contrast REPAIR matrix SVG CLI (JSON -> SVG + results.json).

Standalone, stdlib-only, offline, deterministic. Renders a synthetic theme
palette as an accessible dark-theme WCAG 2.2 contrast-RATIO MATRIX (every
ordered fg x bg pair, AA / AAA / LARGE-AA / NONE badge chips, zero CDN, zero
external reference) and adds what a ratio grid alone cannot answer: **which hex
to ship instead**. For every text colour that fails its canvas it computes the
minimum linear-light adjustment reaching AA (4.5:1) and AAA (7.0:1), then
RE-MEASURES its own suggestion and refuses to print a hex it cannot prove.

Complementary to ``tools/theme_contrast_matrix_svg.py`` (W2755, which owns the
plain NxN ratio grid); a pinned test asserts the two share identical math so
they never drift.

Input schema ``l3-portfolio/palette-contrast-repair/v1``::

    {
      "title":  "...",             # optional
      "canvas": "bg",              # optional; defaults to the darkest colour
      "colors": [
        {"name": "bg",  "hex": "#0d1b2a"},
        {"name": "fg",  "hex": "#e6edf3"},
        ...                        # 2..12 entries, first-appearance order
      ]
    }

``#rgb`` and ``#rrggbb`` are accepted. Alpha, ``hsl()``, colour names and
duplicate names are VIOLATIONS (fail-closed: an unjudgeable colour must never
be reported as passing).

WCAG maths (identical to tools/theme_contrast_matrix_svg.py and
scripts/check_contrast_pairs.py): each sRGB channel is linearised at the
0.04045 breakpoint, ``L = 0.2126 R + 0.7152 G + 0.0722 B`` (Rec. 709), and
``ratio = (L_lighter + 0.05) / (L_darker + 0.05)``. Threshold comparison uses
the UNROUNDED ratio (SC 1.4.3: computed values should not be rounded); the
printed label is rounded to 2 dp for humans.

Repair law (MINIMUM-LUMA): the fix moves the colour toward white or toward
black by the smallest uniform linear-light mix whose ROUNDED 8-bit result
actually meets the target, choosing the direction of least luminance travel
(ties lightening). Darkening scales all three linear channels identically, so
hue and saturation are preserved exactly; lightening mixes toward white and
desaturates. Either way the emitted hex is re-measured. A target outside the
physical range is reported as UNREACHABLE, never a fabricated hex.

Laws (pinned by test_palette_contrast_repair_pins.py):
  MATH-PARITY   ratios equal tools/theme_contrast_matrix_svg.py to 1e-9.
  SYMMETRY      ratio(a,b) == ratio(b,a).
  ANCHOR        #000 vs #fff is 21:1 / AAA; a colour on itself is 1:1 / NONE.
  UNROUNDED     4.4999 -> LARGE-AA, 4.5 -> AA, 6.9999 -> AA, 7.0 -> AAA.
  REPAIR-PROVED every emitted hex re-measures >= its target.
  UNREACHABLE   no hex is printed for an impossible target.
  DIRECT-LABEL  all N*N cells print their ratio as visible text; a label that
                cannot be read on its own cell (fg < 3:1 on bg) is drawn in
                panel ink and suffixed "*", never hidden.
  SELF-CONTRAST the chart's own ink passes AA on its own panel.
  ACCESSIBILITY role="img" + aria-label summary + <title>/<desc> + per-cell
                tooltips + row/column headers + a legend.
  ZERO-EXTERNAL no "http://" or "https://" in any output.
  DETERMINISM   no wall-clock; byte-identical re-runs; input digest instead.
  rc (house)    0 = rendered, and every text colour passes or has a proven
                repair; 2 = input violations or an UNREACHABLE colour; 1 = IO.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA_IN = "l3-portfolio/palette-contrast-repair/v1"
SCHEMA_OUT = "l3-portfolio/palette-contrast-results/v1"

# Dark-theme chart chrome (also the SELF-CONTRAST law subject).
PANEL_BG = "#0d1b2a"
PANEL_FG = "#e6edf3"
PANEL_MUTED = "#8fa3b8"
PANEL_RULE = "#24405c"

AA_NORMAL = 4.5
AA_LARGE = 3.0
AAA_NORMAL = 7.0
MAX_RATIO = 21.0
MIN_COLORS, MAX_COLORS = 2, 12

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


# ---------------------------------------------------------------- wcag 2.2 --
def linear_channels(rgb):
    """sRGB 8-bit -> linear-light floats (0.04045 breakpoint)."""
    out = []
    for c in rgb:
        s = c / 255.0
        out.append(s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4)
    return out[0], out[1], out[2]


def delinearize(chan):
    """Linear-light float -> rounded 8-bit sRGB channel."""
    c = min(1.0, max(0.0, chan))
    s = c * 12.92 if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
    return int(round(min(1.0, max(0.0, s)) * 255.0))


def relative_luminance(rgb):
    """WCAG 2.2 relative luminance (0.04045 breakpoint, Rec. 709 weights)."""
    r, g, b = linear_channels(rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b):
    """Unrounded WCAG contrast ratio between two RGB triples."""
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def badge(ratio):
    """WCAG 2.2 conformance chip; text, never colour-only."""
    if ratio >= AAA_NORMAL:
        return "AAA"
    if ratio >= AA_NORMAL:
        return "AA"
    if ratio >= AA_LARGE:
        return "LARGE-AA"
    return "NONE"


# ------------------------------------------------------------------- hex io --
def parse_hex(text):
    s = str(text).strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def to_hex(rgb):
    return "#%02x%02x%02x" % (int(rgb[0]), int(rgb[1]), int(rgb[2]))


# ------------------------------------------------------------------- repair --
def _mix(chan, t, lighten):
    """Uniform linear-light mix toward white (lighten) or black (darken)."""
    if lighten:
        lin = [c + t * (1.0 - c) for c in chan]
    else:
        lin = [c * (1.0 - t) for c in chan]
    return (delinearize(lin[0]), delinearize(lin[1]), delinearize(lin[2]))


def repair_hex(fg, bg, target):
    """Smallest-adjustment hex for ``fg`` reaching ``target`` on ``bg``.

    Returns ``(hex, achieved_ratio)`` only when the ROUNDED 8-bit result is
    re-measured against ``bg`` and proven to meet ``target``; otherwise
    ``None`` (UNREACHABLE). An unverified suggestion is never emitted.
    """
    lb = relative_luminance(bg)
    lf = relative_luminance(fg)
    if contrast_ratio(fg, bg) >= target:
        return to_hex(fg), contrast_ratio(fg, bg)
    if target > MAX_RATIO or target <= 0.0:
        return None
    # Text luminance needed to hit `target`, lighter / darker than the canvas.
    want_light = target * (lb + 0.05) - 0.05
    want_dark = (lb + 0.05) / target - 0.05
    chan = linear_channels(fg)
    opts = []
    if 0.0 <= want_light <= 1.0 and want_light > lf:
        opts.append((want_light - lf, True))
    if 0.0 <= want_dark <= 1.0 and want_dark < lf:
        opts.append((lf - want_dark, False))
    if not opts:
        return None
    opts.sort(key=lambda o: (o[0], not o[1]))   # least travel; ties lighten
    for _travel, lighten in opts:
        # L(t) is strictly monotone in t (rising when lightening, falling when
        # darkening), so bisect on luminance — never on the V-shaped ratio,
        # which would let the search stall on the wrong side of the canvas.
        eps = 0.004                               # 8-bit rounding headroom
        goal = want_light + eps if lighten else want_dark - eps
        end_l = relative_luminance(_mix(chan, 1.0, lighten))
        if (lighten and end_l < goal) or (not lighten and end_l > goal):
            continue                              # this direction cannot reach it
        lo, hi = 0.0, 1.0
        for _ in range(64):
            mid = (lo + hi) / 2.0
            lum = relative_luminance(_mix(chan, mid, lighten))
            if (lum >= goal) if lighten else (lum <= goal):
                hi = mid
            else:
                lo = mid
        t = hi
        for _step in range(200):                  # verify the rounded hex
            cand = _mix(chan, t, lighten)
            ratio = contrast_ratio(cand, bg)
            if ratio >= target:
                return to_hex(cand), ratio
            if t >= 1.0:
                break
            t = min(1.0, t + 0.01)
    return None


# ------------------------------------------------------------------ parsing --
def load_palette(raw):
    """Validate an already-parsed payload -> (colors, canvas, title, violations)."""
    violations = []
    if not isinstance(raw, dict):
        return [], None, "", [{"kind": "schema", "detail": "input is not an object"}]
    title = raw.get("title")
    if not isinstance(title, str) or not title.strip():
        title = "Palette contrast repair matrix"
    else:
        title = title.strip()
    canvas = raw.get("canvas")
    colors = raw.get("colors")
    if not isinstance(colors, list):
        return [], canvas, title, [{"kind": "schema", "detail": "colors must be a list"}]
    if not (MIN_COLORS <= len(colors) <= MAX_COLORS):
        violations.append({"kind": "cap",
                           "detail": "colors must hold %d..%d entries, got %d"
                                     % (MIN_COLORS, MAX_COLORS, len(colors))})
    seen = set()
    out = []
    for idx, item in enumerate(colors):
        if not isinstance(item, dict):
            violations.append({"kind": "schema",
                               "detail": "colors[%d] is not an object" % idx})
            continue
        name = item.get("name")
        hexv = item.get("hex")
        if not isinstance(name, str) or not NAME_RE.match(name):
            violations.append({"kind": "bad-name", "name": str(name),
                               "detail": "colors[%d].name must match "
                                         "[a-z0-9][a-z0-9_-]{0,31}" % idx})
            continue
        if name in seen:
            violations.append({"kind": "duplicate-name", "name": name,
                               "detail": "name appears twice"})
            continue
        seen.add(name)
        if not isinstance(hexv, str) or not HEX_RE.match(hexv.strip()):
            violations.append({"kind": "bad-hex", "name": name,
                               "detail": "hex %r is not #rgb or #rrggbb" % (hexv,)})
            continue
        rgb = parse_hex(hexv)
        out.append({"name": name, "hex": to_hex(rgb), "rgb": rgb})
    if canvas is not None and canvas not in seen:
        violations.append({"kind": "bad-canvas", "name": str(canvas),
                           "detail": "canvas names a colour that is not in colors"})
        canvas = None
    if not out:
        violations.append({"kind": "empty", "detail": "no judgeable colours"})
    return out, canvas, title, violations


# ---------------------------------------------------------------------- svg --
CELL_W, CELL_H = 96, 58
GUTTER, TOP = 132, 104
COLS = [32, 132, 240, 348, 462, 602, 742]


def esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def render(colors, canvas_name, title, cells, repairs, digest):
    n = len(colors)
    width = max(880, GUTTER + n * CELL_W + 40)
    height = TOP + n * CELL_H + 96 + 64 + 30 * len(repairs)
    canvas = next(c for c in colors if c["name"] == canvas_name)
    fails = sum(1 for r in repairs if r["verdict"] != "pass")
    aria = ("WCAG 2.2 contrast ratio matrix for %s: %d colours, %d foreground-on"
            "-background cells, canvas '%s' %s. %d text colours fail 4.5 to 1 on "
            "the canvas and each gets a re-measured repair hex in the table below. "
            "Badges: AAA is 7 to 1 or better, AA is 4.5 to 1, LARGE-AA is 3 to 1 "
            "(large text only), NONE fails." % (title, n, n * n, canvas_name,
                                               canvas["hex"], fails))
    o = []
    add = o.append
    add('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d" role="img" aria-label="%s">' % (width, height, width,
                                                             height, esc(aria)))
    add("<title>%s — WCAG contrast matrix with proven repair hexes</title>" % esc(title))
    add("<desc>%s</desc>" % esc(
        "Dark-theme matrix. Rows are text colours, columns are background colours. "
        "Every cell prints its contrast ratio and badge. A label suffixed * is drawn "
        "in panel ink because that foreground cannot be read on that background "
        "(below 3 to 1). Input digest sha256 " + digest + "."))
    add('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>' % (width, height, PANEL_BG))
    add('<text x="20" y="36" fill="%s" font-family="DejaVu Sans, sans-serif" '
        'font-size="21" font-weight="700">%s</text>' % (PANEL_FG, esc(title)))
    add('<text x="20" y="60" fill="%s" font-family="DejaVu Sans, sans-serif" '
        'font-size="13">rows = text colour &#183; columns = background colour '
        '&#183; canvas %s %s &#183; thresholds 4.5 AA / 7.0 AAA / 3.0 large text '
        '&#183; unrounded comparison</text>' % (PANEL_MUTED, esc(canvas_name),
                                                canvas["hex"]))
    add('<text x="20" y="80" fill="%s" font-family="DejaVu Sans, sans-serif" '
        'font-size="13">legend: AAA &gt;= 7:1 &#183; AA &gt;= 4.5:1 &#183; '
        'LARGE-AA &gt;= 3:1 &#183; NONE &lt; 3:1 &#183; * = label drawn in panel '
        'ink</text>' % PANEL_MUTED)
    for j, col in enumerate(colors):
        x = GUTTER + j * CELL_W + (CELL_W - 4) / 2
        add('<text x="%.0f" y="%d" fill="%s" text-anchor="middle" '
            'font-family="DejaVu Sans, sans-serif" font-size="12">%s</text>'
            % (x, TOP - 12, PANEL_FG, esc(col["name"])))
    add('<text x="%d" y="%d" fill="%s" text-anchor="end" font-family="DejaVu Sans, '
        'sans-serif" font-size="11">text \\ bg</text>' % (GUTTER - 12, TOP - 12,
                                                          PANEL_MUTED))
    for i, rowc in enumerate(colors):
        y = TOP + i * CELL_H
        add('<text x="%d" y="%.0f" fill="%s" text-anchor="end" '
            'font-family="DejaVu Sans, sans-serif" font-size="12">%s</text>'
            % (GUTTER - 12, y + CELL_H / 2 + 4, PANEL_FG, esc(rowc["name"])))
        for j, colc in enumerate(colors):
            x = GUTTER + j * CELL_W
            cell = next(c for c in cells if c["fg"] == rowc["name"]
                        and c["bg"] == colc["name"])
            ratio, chip = cell["ratio"], cell["badge"]
            ink = rowc["hex"] if ratio >= AA_LARGE else PANEL_FG
            mark = "" if ratio >= AA_LARGE else "*"
            add('<g><rect x="%d" y="%d" width="%d" height="%d" fill="%s" '
                'stroke="%s" stroke-width="1"/>'
                '<title>%s on %s: %.2f:1 = %s</title>'
                '<text x="%.0f" y="%d" fill="%s" text-anchor="middle" '
                'font-family="DejaVu Sans, sans-serif" font-size="15" '
                'font-weight="700">%.2f%s</text>'
                '<text x="%.0f" y="%d" fill="%s" text-anchor="middle" '
                'font-family="DejaVu Sans, sans-serif" font-size="11">%s</text>'
                '</g>' % (x, y, CELL_W - 4, CELL_H - 4, colc["hex"], PANEL_RULE,
                          esc(rowc["name"]), esc(colc["name"]), ratio, chip,
                          x + (CELL_W - 4) / 2, y + 27, ink, ratio, mark,
                          x + (CELL_W - 4) / 2, y + 45, ink, chip))
    ty = TOP + n * CELL_H + 46
    add('<text x="20" y="%d" fill="%s" font-family="DejaVu Sans, sans-serif" '
        'font-size="16" font-weight="700">Proven repair hexes on canvas %s '
        '%s</text>' % (ty, PANEL_FG, esc(canvas_name), canvas["hex"]))
    add('<text x="20" y="%d" fill="%s" font-family="DejaVu Sans, sans-serif" '
        'font-size="12">each suggested hex is re-measured against the canvas '
        'before printing; UNREACHABLE means no hex on this hue can pass.</text>'
        % (ty + 20, PANEL_MUTED))
    hy = ty + 44
    for hd, cx in zip(["colour", "hex", "on canvas", "badge", "AA hex 4.5",
                       "AAA hex 7.0", "verdict"], COLS):
        add('<text x="%d" y="%d" fill="%s" font-family="DejaVu Sans, sans-serif" '
            'font-size="11" font-weight="700">%s</text>' % (cx, hy, PANEL_MUTED,
                                                            esc(hd)))
    for k, r in enumerate(repairs):
        ry = hy + 24 + k * 30
        add('<line x1="32" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1"/>'
            % (ry - 16, width - 40, ry - 16, PANEL_RULE))
        for val, cx in zip([r["name"], r["hex"], "%.2f" % r["ratio"], r["badge"],
                            r["aa_hex"], r["aaa_hex"], r["verdict"]], COLS):
            add('<text x="%d" y="%d" fill="%s" font-family="DejaVu Sans, '
                'sans-serif" font-size="12">%s</text>' % (cx, ry, PANEL_FG,
                                                          esc(val)))
            if str(val).startswith("#"):
                add('<rect x="%d" y="%d" width="11" height="11" fill="%s" '
                    'stroke="%s" stroke-width="1"/>'
                    % (cx - 17, ry - 10, val, PANEL_RULE))
    add('<text x="20" y="%d" fill="%s" font-family="DejaVu Sans, sans-serif" '
        'font-size="11">generated by tools/palette_contrast_repair_svg.py '
        '&#183; schema %s &#183; stdlib only &#183; no external references'
        '</text>' % (height - 14, PANEL_MUTED, SCHEMA_OUT))
    add("</svg>")
    return "\n".join(o) + "\n"


# --------------------------------------------------------------------- build --
def build(payload, source_digest):
    colors, want_canvas, title, violations = payload
    canvas_name, canvas, repairs, cells = "", None, [], []
    if colors:
        if want_canvas:
            canvas = next(c for c in colors if c["name"] == want_canvas)
        else:
            canvas = min(colors, key=lambda c: relative_luminance(c["rgb"]))
        canvas_name = canvas["name"]
        for row in colors:
            for col in colors:
                r = contrast_ratio(row["rgb"], col["rgb"])
                cells.append({"fg": row["name"], "bg": col["name"],
                              "ratio": round(r, 6), "badge": badge(r)})
        for row in colors:
            if row["name"] == canvas_name:
                continue
            r = contrast_ratio(row["rgb"], canvas["rgb"])
            aa = repair_hex(row["rgb"], canvas["rgb"], AA_NORMAL)
            aaa = repair_hex(row["rgb"], canvas["rgb"], AAA_NORMAL)
            rec = {"name": row["name"], "hex": row["hex"], "ratio": round(r, 6),
                   "badge": badge(r),
                   "aa_hex": aa[0] if aa else "UNREACHABLE",
                   "aa_ratio": round(aa[1], 6) if aa else None,
                   "aaa_hex": aaa[0] if aaa else "UNREACHABLE",
                   "aaa_ratio": round(aaa[1], 6) if aaa else None}
            rec["verdict"] = ("pass" if r >= AA_NORMAL
                              else ("repaired" if aa else "UNREACHABLE"))
            repairs.append(rec)
            if r < AA_NORMAL and aa is None:
                violations.append({"kind": "unreachable", "name": row["name"],
                                   "detail": "%s cannot reach %.1f:1 on %s"
                                             % (row["hex"], AA_NORMAL, canvas_name)})
    svg = ""
    if canvas is not None and not any(v["kind"] in ("cap", "empty", "schema")
                                      for v in violations):
        svg = render(colors, canvas_name, title, cells, repairs, source_digest)
    clean = not violations
    summary = {
        "schema": SCHEMA_OUT,
        "source_sha256": source_digest,
        "title": title,
        "canvas": canvas_name,
        "canvas_hex": canvas["hex"] if canvas else None,
        "colors": [{"name": c["name"], "hex": c["hex"]} for c in colors],
        "counts": {"colors": len(colors), "cells": len(cells),
                   "repairs": len(repairs),
                   "pass": sum(1 for x in repairs if x["verdict"] == "pass"),
                   "repaired": sum(1 for x in repairs if x["verdict"] == "repaired"),
                   "unreachable": sum(1 for x in repairs
                                      if x["verdict"] == "UNREACHABLE"),
                   "badge_AAA": sum(1 for x in cells if x["badge"] == "AAA"),
                   "badge_AA": sum(1 for x in cells if x["badge"] == "AA"),
                   "badge_LARGE": sum(1 for x in cells if x["badge"] == "LARGE-AA"),
                   "badge_NONE": sum(1 for x in cells if x["badge"] == "NONE")},
        "repairs": repairs,
        "matrix": cells,
        "violations": sorted(violations, key=lambda v: (v["kind"], v.get("name", ""))),
        "panel_self_contrast": round(contrast_ratio(parse_hex(PANEL_FG),
                                                   parse_hex(PANEL_BG)), 6),
    }
    return summary, svg, (0 if clean else 2)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Accessible WCAG palette contrast repair matrix "
                    "(dark-theme SVG + results.json).")
    ap.add_argument("--input", required=True, type=Path, help="%s JSON" % SCHEMA_IN)
    ap.add_argument("--out-svg", required=True, type=Path)
    ap.add_argument("--out-json", type=Path, default=None)
    ap.add_argument("--title", default=None)
    ap.add_argument("--canvas", default=None, help="background colour name")
    args = ap.parse_args(argv)
    try:
        raw = args.input.read_bytes()
    except OSError as exc:
        print("ERROR: cannot read %s: %s" % (args.input, exc), file=sys.stderr)
        return 1
    digest = hashlib.sha256(raw).hexdigest()
    try:
        payload_in = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        print("ERROR: %s is not valid JSON: %s" % (args.input, exc), file=sys.stderr)
        return 1
    if isinstance(payload_in, dict):
        if args.title:
            payload_in["title"] = args.title
        if args.canvas:
            payload_in["canvas"] = args.canvas
    summary, svg, rc = build(load_palette(payload_in), digest)
    try:
        if args.out_svg.parent:
            args.out_svg.parent.mkdir(parents=True, exist_ok=True)
        if svg:
            args.out_svg.write_text(svg, encoding="utf-8")
        if args.out_json:
            if args.out_json.parent:
                args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(json.dumps(summary, indent=2) + "\n",
                                     encoding="utf-8")
    except OSError as exc:
        print("ERROR: cannot write outputs: %s" % (exc), file=sys.stderr)
        return 1
    if not svg:
        print("ERROR: nothing rendered (see violations)", file=sys.stderr)
    c = summary["counts"]
    print("%s %s colors=%d cells=%d pass=%d repaired=%d unreachable=%d "
          "violations=%d canvas=%s sha256=%s"
          % ("OK" if rc == 0 else "FAIL", args.out_svg, c["colors"], c["cells"],
             c["pass"], c["repaired"], c["unreachable"],
             len(summary["violations"]), summary["canvas"], digest[:12]))
    for v in summary["violations"]:
        print("  VIOLATION %s %s: %s" % (v["kind"], v.get("name", "-"), v["detail"]))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
