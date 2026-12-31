#!/usr/bin/env python3
"""check_sparkline_contrast.py — inline SVG sparkline contrast audit.

Audits inline ``<svg>`` sparklines embedded in local HTML (and standalone
``.svg`` files) for foreground/background contrast of the chart marks:

Findings (move the exit code)
  S1_stroke_below_3    a <polyline>/<path> stroke vs the resolved chart
                       background is below 3.0:1 (WCAG 1.4.11 non-text).
  S2_series_pair_below_3  two strokes in the SAME svg are below 3.0:1
                       apart: the two series are indistinguishable.
  S3_fill_below_3      a closed <path>/<polyline> fill (not ``none``) vs
                       the background is below 3.0:1.

Advisories (never move the exit code)
  A1_unresolvable_paint  paint is ``url(#gradient)``, ``currentColor``,
                       ``none`` (stroke), or a name outside the built-in
                       table: not a solid colour, judged as unresolvable.
  A2_assumed_background  no backdrop rect and no svg ``background`` style:
                       the background was assumed ``#ffffff``.

Measurement laws (stated because they are observable)
  * Parsed with html.parser (stdlib): tag/attribute names case-insensitive,
    line numbers from getpos(). Only <polyline> and <path> are marks;
    <rect> is backdrop only; <text>/<circle> are not sparkline marks.
  * Background resolution, first match wins: (1) a <rect> with a solid
    fill, x<=0, y<=0 covering >=90% of the viewBox width and height
    (any such rect when viewBox is unparseable); (2) ``background`` /
    ``background-color`` in the root <svg> style attribute; (3) ``#ffffff``
    with an A2 advisory.
  * Colours: ``#rgb``, ``#rrggbb``, ``rgb()``/``rgba()`` (alpha ignored),
    and a built-in table of common CSS names. Anything else is A1.
  * Contrast: WCAG 2.x ratio (L1+0.05)/(L2+0.05) over linearised sRGB
    (0.04045 breakpoint, 0.2126/0.7152/0.0722 weights). Threshold is
    ``--min-ratio`` (default 3.0); a ratio exactly at the threshold passes.
  * S2 pairs are canonical (first-seen order) and reported once per pair;
    a stroke already failing S1 still participates in S2.
  * Deterministic: findings sorted by (law, file, line, detail).

Divergence check (why a new tool)
  scripts/check_svg_contrast.py (W173) audits rendered diagram SVGs:
  text fills and --all-fills shape fills vs background, no stroke pairs.
  tools/check_chart_palette_contrast.py audits JSON palettes, including
  adjacent-series pairs, but never parses markup. This tool parses inline
  HTML sparklines and judges STROKES (the sparkline mark) plus stroke
  pairs. Disjoint input and disjoint mark type.

Exit contract: 0 = clean, 2 = findings, 1 = usage/IO error (fail-closed).
Same 0/2/1 family as tools/check_srcset_parity.py (W315).

Stdlib only: argparse, html.parser, json, os, re, sys.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/sparkline-contrast-audit/v1"
TOOL_NAME = "tools/check_sparkline_contrast.py"

FINDING_LAWS = ("S1_stroke_below_3", "S2_series_pair_below_3",
                "S3_fill_below_3")
ADVISORY_LAWS = ("A1_unresolvable_paint", "A2_assumed_background")

_NAMED = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "green": (0, 128, 0), "lime": (0, 255, 0), "blue": (0, 0, 255),
    "yellow": (255, 255, 0), "cyan": (0, 255, 255), "magenta": (255, 0, 255),
    "gray": (128, 128, 128), "grey": (128, 128, 128),
    "silver": (192, 192, 192), "maroon": (128, 0, 0),
    "purple": (128, 0, 128), "teal": (0, 128, 128),
    "navy": (0, 0, 128), "orange": (255, 165, 0),
    "pink": (255, 192, 203), "brown": (165, 42, 42),
}
_HEX_RE = re.compile(r"^#([0-9a-f]{3}|[0-9a-f]{6})$", re.I)
_RGB_RE = re.compile(
    r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})", re.I)


def parse_color(value):
    """Return (r, g, b) 0-255 or None when not a resolvable solid colour."""
    if not value:
        return None
    v = value.strip()
    m = _HEX_RE.match(v)
    if m:
        h = m.group(1)
        if len(h) == 3:
            return tuple(int(c * 2, 16) for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = _RGB_RE.match(v)
    if m:
        rgb = tuple(int(g) for g in m.groups())
        return rgb if all(0 <= c <= 255 for c in rgb) else None
    return _NAMED.get(v.lower())


def _linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb) -> float:
    r, g, b = (_linear(c / 255.0) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _num(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _viewbox_dims(value):
    if not value:
        return None
    parts = re.split(r"[\s,]+", value.strip())
    if len(parts) != 4:
        return None
    try:
        dims = tuple(float(p) for p in parts)
    except ValueError:
        return None
    return dims if dims[2] > 0 and dims[3] > 0 else None


class _SvgParser(HTMLParser):
    """Collects, per <svg>, backdrop candidates and marks in document order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.svgs = []
        self._cur = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        ad = dict(attrs)
        if tag == "svg":
            self._cur = {"line": self.getpos()[0], "attrs": ad,
                         "rects": [], "marks": []}
            self.svgs.append(self._cur)
        elif self._cur is not None:
            if tag == "rect":
                self._cur["rects"].append((self.getpos()[0], ad))
            elif tag in ("polyline", "path"):
                self._cur["marks"].append((self.getpos()[0], tag, ad))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag.lower() == "svg":
            self._cur = None


def _resolve_background(svg: dict):
    """Return (rgb, assumed_bool)."""
    dims = _viewbox_dims(svg["attrs"].get("viewbox"))
    for _line, ad in svg["rects"]:
        fill = parse_color(ad.get("fill", ""))
        if fill is None or ad.get("fill", "").strip().lower() == "none":
            continue
        if _num(ad.get("x"), 0) > 0 or _num(ad.get("y"), 0) > 0:
            continue
        w, h = _num(ad.get("width")), _num(ad.get("height"))
        if dims is None or (w is not None and h is not None
                            and w >= 0.9 * dims[2] and h >= 0.9 * dims[3]):
            return fill, False
    style = svg["attrs"].get("style", "")
    m = re.search(r"background(?:-color)?\s*:\s*([^;]+)", style, re.I)
    if m:
        rgb = parse_color(m.group(1))
        if rgb is not None:
            return rgb, False
    return (255, 255, 255), True


def _audit_svg(path: str, svg: dict, min_ratio: float):
    findings, advisories = [], []
    bg, assumed = _resolve_background(svg)
    if assumed:
        advisories.append({"law": "A2_assumed_background", "file": path,
                           "line": svg["line"],
                           "detail": "no backdrop rect or svg background "
                                     "style: assumed #ffffff"})
    strokes = []  # (line, rgb, ident) for S2 pairing
    for line, tag, ad in svg["marks"]:
        ident = ad.get("id") or ad.get("class") or f"<{tag}>"
        stroke_raw = ad.get("stroke")
        if stroke_raw and stroke_raw.strip().lower() != "none":
            rgb = parse_color(stroke_raw)
            if rgb is None:
                advisories.append({"law": "A1_unresolvable_paint", "file": path,
                                   "line": line,
                                   "detail": f"{ident}: stroke "
                                             f"{stroke_raw!r} is not a solid "
                                             "colour"})
            else:
                ratio = contrast_ratio(rgb, bg)
                if ratio < min_ratio:
                    findings.append({"law": "S1_stroke_below_3", "file": path,
                                     "line": line,
                                     "detail": f"{ident}: stroke "
                                               f"{stroke_raw!r} vs background "
                                               f"{ratio:.2f}:1 < {min_ratio:g}:1"})
                strokes.append((line, rgb, ident))
        fill_raw = ad.get("fill")
        if fill_raw and fill_raw.strip().lower() != "none":
            rgb = parse_color(fill_raw)
            if rgb is None:
                advisories.append({"law": "A1_unresolvable_paint", "file": path,
                                   "line": line,
                                   "detail": f"{ident}: fill {fill_raw!r} "
                                             "is not a solid colour"})
            else:
                ratio = contrast_ratio(rgb, bg)
                if ratio < min_ratio:
                    findings.append({"law": "S3_fill_below_3", "file": path,
                                     "line": line,
                                     "detail": f"{ident}: fill "
                                               f"{fill_raw!r} vs background "
                                               f"{ratio:.2f}:1 < {min_ratio:g}:1"})
    for i, (li, ri, idi) in enumerate(strokes):
        for lj, rj, idj in strokes[i + 1:]:
            ratio = contrast_ratio(ri, rj)
            if ratio < min_ratio:
                findings.append({"law": "S2_series_pair_below_3", "file": path,
                                 "line": lj,
                                 "detail": f"{idi} vs {idj}: {ratio:.2f}:1 "
                                           f"< {min_ratio:g}:1 (series "
                                           "indistinguishable)"})
    return findings, advisories


def audit(paths: list, min_ratio: float = 3.0) -> dict:
    findings, advisories, svgs = [], [], 0
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        parser = _SvgParser()
        parser.feed(text)
        parser.close()
        for svg in parser.svgs:
            svgs += 1
            f, a = _audit_svg(p, svg, min_ratio)
            findings.extend(f)
            advisories.extend(a)
    key = lambda x: (x["law"], x["file"], x["line"], x["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    return {"schema": SCHEMA, "tool": TOOL_NAME, "files": list(paths),
            "min_ratio": min_ratio, "findings": findings,
            "advisories": advisories,
            "counts": {"files": len(paths), "svgs": svgs,
                       "findings": len(findings),
                       "advisories": len(advisories)}}


def _esc(s: str) -> str:
    return s.replace("|", "\\|")


def render_md(env: dict, title: str) -> str:
    out = [f"# {title}", "",
           f"`{env['tool']}` — schema `{env['schema']}` — exit contract "
           "0 clean / 2 findings / 1 error", "",
           "## Summary", "",
           f"- Files scanned: {env['counts']['files']}",
           f"- Inline SVGs audited: {env['counts']['svgs']}",
           f"- Min ratio law: {env['min_ratio']:g}:1",
           f"- Findings: {env['counts']['findings']} | "
           f"Advisories: {env['counts']['advisories']}",
           f"- Verdict: {'FINDINGS' if env['counts']['findings'] else 'CLEAN'}",
           "", "## Findings", "",
           "| # | File | Line | Law | Detail |", "|---:|---|---:|---|---|"]
    for i, f in enumerate(env["findings"], 1):
        out.append(f"| {i} | {_esc(f['file'])} | {f['line']} | {f['law']} | "
                   f"{_esc(f['detail'])} |")
    if not env["findings"]:
        out.append("| — | — | — | — | none |")
    out += ["", "## Advisories", "",
            "| # | File | Line | Law | Detail |", "|---:|---|---:|---|---|"]
    for i, a in enumerate(env["advisories"], 1):
        out.append(f"| {i} | {_esc(a['file'])} | {a['line']} | {a['law']} | "
                   f"{_esc(a['detail'])} |")
    if not env["advisories"]:
        out.append("| — | — | — | — | none |")
    out.append("")
    return "\n".join(out) + "\n"


def _write_atomic(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Inline SVG sparkline contrast audit: stroke vs "
                    "background, stroke pairs, fills (WCAG 3:1 non-text).")
    ap.add_argument("files", nargs="*", help="HTML or .svg files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory whose *.html and *.svg files are audited "
                         "(repeatable)")
    ap.add_argument("--min-ratio", type=float, metavar="R", default=3.0,
                    help="minimum contrast ratio (default 3.0)")
    ap.add_argument("--json", action="store_true", help="print the envelope")
    ap.add_argument("--out", metavar="PATH",
                    help="write the Markdown report to PATH (atomic); with "
                         "--json also write <stem>.json")
    ap.add_argument("--quiet", action="store_true", help="suppress the report")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)
    if args.min_ratio <= 1:
        print("error: --min-ratio must be > 1", file=sys.stderr)
        return 1
    paths = list(args.files)
    for root in args.root:
        if not os.path.isdir(root):
            print(f"error: --root is not a directory: {root}", file=sys.stderr)
            return 1
        paths.extend(sorted(
            os.path.join(root, n) for n in os.listdir(root)
            if n.endswith((".html", ".svg"))
            and os.path.isfile(os.path.join(root, n))))
    if not paths:
        print("error: no input files (pass FILE... or --root DIR)",
              file=sys.stderr)
        return 1
    for p in paths:
        if not os.path.isfile(p):
            print(f"error: not a file: {p}", file=sys.stderr)
            return 1
    try:
        env = audit(paths, args.min_ratio)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    title = args.title or (
        f"Sparkline Contrast Audit \u2014 {os.path.basename(paths[0])}")
    md = render_md(env, title)
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem = args.out[:-3] if args.out.endswith(".md") else args.out
            _write_atomic(stem + ".json", json.dumps(env, indent=2) + "\n")
    if args.json:
        print(json.dumps(env, indent=2))
    elif not args.quiet:
        print(md)
    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
