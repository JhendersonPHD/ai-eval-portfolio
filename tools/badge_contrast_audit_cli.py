#!/usr/bin/env python3
"""Badge contrast audit: WCAG AA/AAA luminance ratios for status/tag badges.

Input JSON: a list, or ``{badges|entries|tags|items: [...]}``. Each badge
needs an identity (``name``/``id``/``label``) and base ``fg``/``bg`` hex
colors (``#rgb``/``#rrggbb``), optionally ``size`` (``normal`` default or
``large``) and per-theme overrides ``themes: {light: {fg, bg},
dark: {fg, bg}}`` (missing theme falls back to the base pair). Both themes
are always evaluated. Thresholds (unrounded): normal AA 4.5 / AAA 7,
large AA 3 / AAA 4.5. ``--level`` selects the bar (default ``aa``).
``--json`` prints rows + summary. Exit 0 all pass, 1 any fail, 2 bad
input. Stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/badge-contrast-audit/v1"
_LIST_KEYS = ("badges", "entries", "tags", "items")
_ID_KEYS = ("name", "id", "label")
_THEMES = ("light", "dark")
_THRESHOLDS = {"normal": {"aa": 4.5, "aaa": 7.0}, "large": {"aa": 3.0, "aaa": 4.5}}
_HEX_RE = re.compile(r"^#(?:[0-9a-f]{3}|[0-9a-f]{6})$", re.IGNORECASE)


class InputError(ValueError):
    pass


def parse_hex(value, where):
    if not isinstance(value, str) or not _HEX_RE.match(value.strip()):
        raise InputError(f"{where}: hex color required, got {value!r}")
    digits = value.strip()[1:]
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))


def luminance(rgb):
    def linear(channel):
        c = channel / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg):
    hi, lo = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _theme_pair(entry, theme, base_fg, base_bg):
    themes = entry.get("themes")
    if isinstance(themes, dict) and isinstance(themes.get(theme), dict):
        override = themes[theme]
        return (override.get("fg", base_fg), override.get("bg", base_bg))
    return base_fg, base_bg


def audit_badges(data, level="aa"):
    """Return (rows, summary) for a badge manifest document."""
    if isinstance(data, list):
        badges = data
    elif isinstance(data, dict):
        badges = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), None)
        if badges is None:
            raise InputError("input must be a list or an object with badges/entries/tags/items")
    else:
        raise InputError("input must be a JSON list or object")
    if not badges:
        raise InputError("no badges")
    if level not in ("aa", "aaa"):
        raise InputError("--level must be aa or aaa")
    rows = []
    for i, entry in enumerate(badges, 1):
        if not isinstance(entry, dict):
            raise InputError(f"badge {i}: object required")
        name = next((entry[k] for k in _ID_KEYS if isinstance(entry.get(k), str) and entry[k].strip()), None)
        if not name:
            raise InputError(f"badge {i}: non-empty name/id/label required")
        if "fg" not in entry or "bg" not in entry:
            raise InputError(f"badge {i}: fg and bg required")
        size = str(entry.get("size", "normal")).strip().lower()
        if size not in _THRESHOLDS:
            raise InputError(f"badge {i}: size must be normal or large")
        base_fg, base_bg = entry["fg"], entry["bg"]
        parse_hex(base_fg, f"badge {i} fg")
        parse_hex(base_bg, f"badge {i} bg")
        for theme in _THEMES:
            fg, bg = _theme_pair(entry, theme, base_fg, base_bg)
            ratio = contrast_ratio(parse_hex(fg, f"badge {i} {theme} fg"),
                                   parse_hex(bg, f"badge {i} {theme} bg"))
            threshold = _THRESHOLDS[size][level]
            rows.append({"name": name, "theme": theme, "size": size, "level": level,
                         "fg": fg, "bg": bg, "ratio": round(ratio, 4),
                         "threshold": threshold, "pass": ratio >= threshold})
    summary = {"schema": SCHEMA, "badges": len(badges), "checks": len(rows),
               "pass": sum(r["pass"] for r in rows), "fail": sum(not r["pass"] for r in rows),
               "level": level}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="badge manifest JSON file, or - for stdin")
    ap.add_argument("--level", default="aa", help="aa (default) or aaa")
    ap.add_argument("--json", action="store_true", help="print rows + summary as JSON")
    ap.add_argument("--out", help="write output to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = audit_badges(json.loads(text), level=args.level)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"badge_contrast_audit: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['name']} [{r['theme']}] {r['fg']} on {r['bg']}: "
                 f"{r['ratio']}:1 (need {r['threshold']}:1) — {'PASS' if r['pass'] else 'FAIL'}"
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['checks']} checks pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
