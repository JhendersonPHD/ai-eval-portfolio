#!/usr/bin/env python3
"""Wave 173 (2026-12-21) — standalone SVG diagram accessibility & contrast validator CLI.

The portfolio ships ~50 chart/diagram SVGs (site/media/charts/**, projects,
case studies). A chart SVG is only accessible when ALL of the following hold,
and this CLI checks exactly those, offline, without a browser:

  A1 viewBox       — the root <svg> declares a parseable viewBox (4 finite
                     numbers, positive width/height). Without it the diagram
                     has no intrinsic coordinate system for scaling.
  A2 <title>       — a non-empty descendant <title> gives the graphic an
                     accessible name for screen readers.
  A3 <desc>        — a non-empty descendant <desc> gives a prose alternative.
  A4 contrast      — every painted foreground (text fill by default, shape
                     fills under --all-fills) is judged against the diagram
                     background with the WCAG 2.x ratio
                     CR = (L_lighter + 0.05) / (L_darker + 0.05), where
                     L = 0.2126 R + 0.7152 G + 0.0722 B over LINEARISED sRGB
                     channels (0.04045 breakpoint), per the SC 1.4.3 note
                     <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>
                     and the BT.709 formulation
                     <https://github.com/agenticoding/agenticoding.github.io/blob/main/COLOR_GUIDE.md>.

Background resolution order (first match wins):
  1. a <rect> covering the whole viewBox origin+size (the chart backdrop),
  2. a `background:` / `background-color:` declaration on the root <svg> style,
  3. the literal `#ffffff` fallback.

Thresholds follow the sibling `check_css_contrast.py` law: TEXT fills are held
to SC 1.4.3 (4.5:1 AA default, 7.0:1 AAA advisory); with --all-fills, non-text
shape fills are held to SC 1.4.11 (3.0:1). Foregrounds whose paint is not a
resolvable solid color (`url(#gradient)`, `none`, `currentColor`, missing) are
reported as SKIP advisories, never as violations — a gradient cannot be judged
as a single pair.

Three properties make an accessible vector graphic (vectroy.com 2026-12
framing): a screen reader can name it (A2), colors meet WCAG contrast (A4),
and color is never the only channel (out of scope here; A3 carries the prose).

Exit codes: `0` = no violations, `2` = violations found, `1` = usage / IO /
malformed-XML error (an unparsable SVG is an ERROR, never a silent pass).

Offline and deterministic: stdlib only, no network, no browser, no writes.
Pure functions (`parse_color`, `rel_luminance`, `contrast_ratio`,
`find_background`, `check_svg`) are importable for pytest pins (see
`test_wave173_check_svg_contrast_pins.py`).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NAMED_COLORS = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "green": (0, 128, 0),
    "blue": (0, 0, 255),
    "yellow": (255, 255, 0),
    "orange": (255, 165, 0),
    "purple": (128, 0, 128),
    "gray": (128, 128, 128),
    "grey": (128, 128, 128),
    "silver": (192, 192, 192),
    "navy": (0, 0, 128),
    "teal": (0, 128, 128),
    "maroon": (128, 0, 0),
    "olive": (128, 128, 0),
    "lime": (0, 255, 0),
    "aqua": (0, 255, 255),
    "fuchsia": (255, 0, 255),
}

_HEX3 = re.compile(r"^#([0-9a-fA-F])([0-9a-fA-F])([0-9a-fA-F])$")
_HEX6 = re.compile(r"^#([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})$")
_RGB = re.compile(r"^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*[\d.]+\s*)?\)$")
_STYLE_FILL = re.compile(r"fill\s*:\s*([^;]+)")
_BG_STYLE = re.compile(r"background(?:-color)?\s*:\s*([^;]+)")
_SKIP_EXACT = {"none", "currentcolor", "inherit", "transparent"}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def parse_color(spec):
    """Solid sRGB color -> (r, g, b) 0-255 ints; None when not a solid color."""
    if spec is None:
        return None
    s = spec.strip().lower()
    if not s or s in _SKIP_EXACT or s.startswith("url("):
        return None
    m = _HEX3.match(s)
    if m:
        return tuple(int(c * 2, 16) for c in m.groups())
    m = _HEX6.match(s)
    if m:
        return tuple(int(c, 16) for c in m.groups())
    m = _RGB.match(s)
    if m:
        rgb = tuple(int(c) for c in m.groups())
        if all(0 <= v <= 255 for v in rgb) and "rgba" not in s:
            return rgb
        if "rgba" in s:
            return None  # translucent: needs a backdrop to composite; skip
    if s in NAMED_COLORS:
        return NAMED_COLORS[s]
    return None


def _linear(channel: int) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_luminance(rgb) -> float:
    r, g, b = (_linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg) -> float:
    lf, lb = rel_luminance(fg), rel_luminance(bg)
    hi, lo = max(lf, lb), min(lf, lb)
    return (hi + 0.05) / (lo + 0.05)


def _viewbox(root):
    raw = root.get("viewBox")
    if raw is None:
        return None
    parts = raw.replace(",", " ").split()
    if len(parts) != 4:
        return None
    try:
        vals = [float(p) for p in parts]
    except ValueError:
        return None
    if not all(math.isfinite(v) for v in vals) or vals[2] <= 0 or vals[3] <= 0:
        return None
    return vals


def find_background(root, viewbox, cli_bg=None):
    """(rgb, source): --background override -> covering rect -> root style -> #ffffff."""
    if cli_bg is not None:
        return cli_bg, "cli-override"
    if viewbox is not None:
        ox, oy, w, h = viewbox
        for el in root.iter():
            if _local(el.tag) not in ("rect", "svg", "image"):
                continue
            try:
                x = float(el.get("x", ox))
                y = float(el.get("y", oy))
                ww = float(el.get("width", w))
                hh = float(el.get("height", h))
            except ValueError:
                continue
            if abs(x - ox) < 0.01 and abs(y - oy) < 0.01 and ww >= w - 0.01 and hh >= h - 0.01:
                c = parse_color(el.get("fill"))
                if c is not None:
                    return c, "covering-rect"
    style = root.get("style") or ""
    m = _BG_STYLE.search(style)
    if m:
        c = parse_color(m.group(1))
        if c is not None:
            return c, "root-style"
    return (255, 255, 255), "fallback-#ffffff"


def _walk(root, inherited_fill):
    """Yield (local_tag, effective_fill) for paint-carrying elements.

    Effective fill = the `fill` attribute, else the `fill:` declaration inside
    the element's `style` attribute (matplotlib emits charts that way), else
    the nearest ancestor's fill.
    """
    for el in root:
        fill = el.get("fill")
        if fill is None:
            m = _STYLE_FILL.search(el.get("style") or "")
            fill = m.group(1) if m else inherited_fill
        tag = _local(el.tag)
        if tag in ("text", "tspan"):
            yield tag, fill
        elif tag in ("rect", "path", "circle", "line", "polygon", "polyline", "ellipse"):
            yield tag, fill
        yield from _walk(el, fill)


def check_svg(path: Path, root: Path | None = None, aa: float = 4.5,
              aaa: float = 7.0, non_text: float = 3.0, all_fills: bool = False,
              cli_bg=None):
    """Full A1-A4 verdict for one SVG file. Returns a result dict."""
    res = {
        "file": str(path) if root is None else str(path.relative_to(root)),
        "viewBox": None, "title": None, "desc": None,
        "background": None, "contrasts": [], "skipped": [],
        "violations": [], "verdict": "PASS",
    }
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        res["verdict"] = "ERROR"
        res["violations"].append(f"malformed-xml: {exc}")
        return res
    root_el = tree.getroot()
    viewbox = _viewbox(root_el)
    res["viewBox"] = viewbox
    if viewbox is None:
        res["violations"].append("A1 viewBox missing or unparsable")

    titles = [t for t in root_el.iter() if _local(t.tag) == "title"]
    title_txt = " ".join(" ".join((t.text or "").split()) for t in titles)
    res["title"] = title_txt or None
    if not title_txt:
        res["violations"].append("A2 <title> missing or empty")

    descs = [t for t in root_el.iter() if _local(t.tag) == "desc"]
    desc_txt = " ".join(" ".join((t.text or "").split()) for t in descs)
    res["desc"] = desc_txt or None
    if not desc_txt:
        res["violations"].append("A3 <desc> missing or empty")

    bg, bg_src = find_background(root_el, viewbox, cli_bg)
    res["background"] = {"rgb": bg, "source": bg_src}

    wanted = ("text", "tspan") if not all_fills else None
    seen = set()
    for tag, fill in _walk(root_el, None):
        if wanted and tag not in wanted:
            continue
        key = (tag, fill)
        if key in seen:
            continue
        seen.add(key)
        fg = parse_color(fill)
        threshold = aa if tag in ("text", "tspan") else non_text
        if fg is None:
            res["skipped"].append({"tag": tag, "fill": fill,
                                   "reason": "non-solid paint"})
            continue
        if fg == bg:
            continue
        ratio = contrast_ratio(fg, bg)
        verdict = "PASS" if ratio >= threshold else "FAIL"
        res["contrasts"].append({
            "tag": tag, "fg": fg, "bg": bg, "ratio": round(ratio, 3),
            "threshold": threshold, "aaa": aaa,
            "grade": "AAA" if ratio >= aaa else ("AA" if ratio >= threshold else "below-AA"),
            "verdict": verdict,
        })
        if verdict == "FAIL":
            res["violations"].append(
                f"A4 {tag} fill #{fg[0]:02x}{fg[1]:02x}{fg[2]:02x} on "
                f"#{bg[0]:02x}{bg[1]:02x}{bg[2]:02x} = {ratio:.2f}:1 < {threshold}:1")
    if res["violations"]:
        res["verdict"] = "FAIL"
    return res


def iter_svgs(root: Path):
    for p in sorted(root.rglob("*.svg")):
        if any(part in (".git", "__pycache__", "node_modules") for part in p.parts):
            continue
        yield p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="directory to scan (default: cwd)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--aa", type=float, default=4.5, help="text AA threshold (default 4.5)")
    ap.add_argument("--aaa", type=float, default=7.0, help="text AAA advisory (default 7.0)")
    ap.add_argument("--non-text", type=float, default=3.0, help="SC 1.4.11 threshold (default 3.0)")
    ap.add_argument("--all-fills", action="store_true",
                    help="judge shape fills at the non-text threshold too")
    ap.add_argument("--background", default=None,
                    help="force the background (#hex or rgb()); overrides covering-rect/root-style")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: --root {root} is not a directory", file=sys.stderr)
        return 1
    cli_bg = parse_color(args.background) if args.background else None
    if args.background and cli_bg is None:
        print(f"error: --background {args.background!r} is not a parsable color",
              file=sys.stderr)
        return 1
    results = []
    for p in iter_svgs(root):
        try:
            results.append(check_svg(p, root, args.aa, args.aaa, args.non_text,
                                     args.all_fills, cli_bg))
        except OSError as exc:
            print(f"error: {p}: {exc}", file=sys.stderr)
            return 1
    n_fail = sum(1 for r in results if r["verdict"] == "FAIL")
    n_err = sum(1 for r in results if r["verdict"] == "ERROR")
    summary = {"files": len(results), "pass": len(results) - n_fail - n_err,
               "fail": n_fail, "error": n_err,
               "violations": sum(len(r["violations"]) for r in results)}
    if args.json:
        print(json.dumps({"schema": 1, "root": str(root),
                          "files": results, "summary": summary}, indent=1))
    else:
        for r in results:
            worst = min((c["ratio"] for c in r["contrasts"]), default=None)
            worst_s = f"{worst:.2f}:1" if worst is not None else "-"
            bg_s = r["background"]["source"] if r["background"] else "-"
            print(f"{r['verdict']:5} {r['file']}"
                  f" | viewBox={'ok' if r['viewBox'] else 'MISSING'}"
                  f" title={'ok' if r['title'] else 'MISSING'}"
                  f" desc={'ok' if r['desc'] else 'MISSING'}"
                  f" | worst={worst_s} bg={bg_s}"
                  f" | skips={len(r['skipped'])}")
            for v in r["violations"]:
                print(f"      - {v}")
        print(f"summary: {summary['files']} files, {summary['pass']} pass, "
              f"{summary['fail']} fail, {summary['error']} error, "
              f"{summary['violations']} violations")
    if n_err:
        return 1
    return 2 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
