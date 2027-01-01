#!/usr/bin/env python3
"""Accessible metric badge SVGs from a verified benchmark summary.

Input: a JSON object with ``metrics``/``results``/``badges``/``entries``
(or a bare list) of ``{"label", "value", "source", "unit"?, "color"?}``.
Every metric MUST carry a non-empty ``source`` (grounded, not invented)
and no L2/GlassThorn reference (strict L3 air-gap). Each pill is a
single rounded rect with label + formatted value, ``role="img"``,
``<title>``/``<desc>`` and an aria-label naming label, value and source.

Contrast is computed, not assumed: the lighter of black/white text is
chosen for the background, and a custom background is stepped toward
black or white until it meets --level (AA 4.5:1, AAA 7:1). Default
palette pairs all exceed 7:1. ``--json`` reports the chosen fg/bg and
measured ratio per pill. Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse
import json
import re
import sys
from html import escape
from pathlib import Path

SCHEMA = "l3-portfolio/score-badge-svg/v1"
_LIST_KEYS = ("metrics", "results", "badges", "entries")
_LABEL_KEYS = ("label", "name", "id")
_SOURCE_KEYS = ("source", "citation", "provenance")
_HEX_RE = re.compile(r"^#(?:[0-9a-f]{3}|[0-9a-f]{6})$", re.IGNORECASE)
_THRESHOLDS = {"aa": 4.5, "aaa": 7.0}
# (bg, fg) pairs, each > 7:1, cycled when no explicit color is given.
_DEFAULT_PAIRS = [("#14532d", "#ffffff"), ("#1e3a8a", "#ffffff"),
                  ("#7c2d12", "#ffffff"), ("#4a044e", "#ffffff"),
                  ("#111827", "#ffffff"), ("#713f12", "#ffffff")]
_FONT_SIZE = 12
_HEIGHT = 28
_PAD = 12
_GAP = 8


class InputError(ValueError):
    pass


def parse_hex(value, where):
    if not isinstance(value, str) or not _HEX_RE.match(value.strip()):
        raise InputError(f"{where}: hex color required, got {value!r}")
    digits = value.strip()[1:]
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))


def _to_hex(rgb):
    return "#%02x%02x%02x" % rgb


def luminance(rgb):
    def linear(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg):
    hi, lo = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _mix(rgb, target, t):
    return tuple(round(c + (target - c) * t) for c in rgb)


def pick_contrast(bg_hex, threshold):
    """Return (fg_hex, bg_hex, ratio) meeting threshold, adjusting bg."""
    bg = parse_hex(bg_hex, "color")
    best = max(("#000000", "#ffffff"),
               key=lambda fg: contrast_ratio(parse_hex(fg, "fg"), bg))
    if contrast_ratio(parse_hex(best, "fg"), bg) >= threshold:
        return best, _to_hex(bg), contrast_ratio(parse_hex(best, "fg"), bg)
    target = 0 if best == "#ffffff" else 255  # darken for white text, lighten for black
    for step in range(1, 17):
        adjusted = _mix(bg, target, step / 16)
        ratio = contrast_ratio(parse_hex(best, "fg"), adjusted)
        if ratio >= threshold:
            return best, _to_hex(adjusted), ratio
    raise InputError(f"color {bg_hex!r}: cannot reach {threshold}:1 contrast")


def format_value(value, unit):
    if unit in ("%", "percent"):
        if not 0 <= value <= 100:
            raise InputError(f"value {value:g} out of range 0-100 for percent")
        return f"{value:g}%"
    if unit in ("proportion", "ratio"):
        if not 0 <= value <= 1:
            raise InputError(f"value {value:g} out of range 0-1 for {unit}")
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return f"{value:g}" + (f" {unit}" if unit else "")


def load_metrics(data, level="aa"):
    if level not in _THRESHOLDS:
        raise InputError("--level must be aa or aaa")
    threshold = _THRESHOLDS[level]
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), None)
        if rows is None:
            raise InputError("input must be a list or an object with metrics/results/badges/entries")
    else:
        raise InputError("input must be a JSON list or object")
    if not rows:
        raise InputError("no metrics")
    out, seen = [], set()
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise InputError(f"metric {n}: object required")
        label = next((row[k] for k in _LABEL_KEYS
                      if isinstance(row.get(k), str) and row[k].strip()), None)
        if not label:
            raise InputError(f"metric {n}: non-empty label/name/id required")
        label = label.strip()
        if len(label) > 60 or any(ord(c) < 32 for c in label):
            raise InputError(f"{label!r}: label too long or contains control characters")
        if label.lower() in seen:
            raise InputError(f"duplicate label {label!r}")
        seen.add(label.lower())
        source = next((row[k] for k in _SOURCE_KEYS
                       if isinstance(row.get(k), str) and row[k].strip()), None)
        if not source:
            raise InputError(f"{label}: non-empty source/citation required")
        if re.search(r"\bL2\b|GlassThorn", label + " " + source, re.IGNORECASE):
            raise InputError(f"{label}: L2 reference breaks the strict L3 air-gap")
        value = row.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InputError(f"{label}: numeric value required, got {value!r}")
        unit = row.get("unit", "")
        if not isinstance(unit, str) or len(unit) > 20:
            raise InputError(f"{label}: unit must be a short string")
        unit = unit.strip()
        color = row.get("color") or row.get("bg")
        if color is None:
            bg, fg = _DEFAULT_PAIRS[len(out) % len(_DEFAULT_PAIRS)]
            ratio = contrast_ratio(parse_hex(fg, "fg"), parse_hex(bg, "bg"))
        else:
            fg, bg, ratio = pick_contrast(color, threshold)
        out.append({"label": label, "value": value, "unit": unit,
                    "display": format_value(value, unit), "source": source.strip(),
                    "fg": fg, "bg": bg, "ratio": round(ratio, 4),
                    "threshold": threshold})
    return out


def _text_width(text):
    return int(len(text) * _FONT_SIZE * 0.62) + 2 * _PAD


def render_svg(metrics):
    """One SVG, one pill per metric, stacked vertically."""
    pills, y = [], 0
    width = 0
    for m in metrics:
        text = f"{m['label']}: {m['display']}"
        width = max(width, _text_width(text))
        pills.append(
            f'<g transform="translate(0,{y})">'
            f'<rect width="{width}" height="{_HEIGHT}" rx="14" fill="{m["bg"]}"/>'
            f'<text x="{_PAD}" y="18" font-family="Verdana, sans-serif" '
            f'font-size="{_FONT_SIZE}" fill="{m["fg"]}">{escape(text)}</text></g>')
        y += _HEIGHT + _GAP
    height = y - _GAP
    aria = "; ".join(f"{m['label']} {m['display']} (source: {m['source']})" for m in metrics)
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(aria)}" '
        f'shape-rendering="geometricPrecision">',
        f"<title>{escape(aria)}</title>",
        f"<desc>{escape(aria)}</desc>",
        *pills, "</svg>"])


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="benchmark summary JSON file, or - for stdin")
    ap.add_argument("--level", default="aa", help="aa (default) or aaa")
    ap.add_argument("--json", action="store_true", help="print normalized metrics + contrast as JSON")
    ap.add_argument("--out", help="write SVG to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        metrics = load_metrics(json.loads(text), level=args.level)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"score_badge_svg: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"schema": SCHEMA, "n": len(metrics), "metrics": metrics}, indent=2))
    else:
        svg = render_svg(metrics)
        if args.out:
            Path(args.out).write_text(svg, encoding="utf-8")
        else:
            print(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
