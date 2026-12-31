#!/usr/bin/env python3
"""Offline accessibility checks for generated SVG charts (stdlib XML only).

Root checks, for every SVG:
  * root element is ``<svg>`` with ``role="img"``;
  * ``viewBox`` is 4 finite numbers with width/height > 0;
  * accessible name: non-empty ``<title>`` child OR non-empty ``aria-label``;
  * no ``<script>`` anywhere in the tree.

Bar-chart checks, when bars are detected (root ``data-chart-type="bar"``,
a ``<g class="bars">``, or a ``<rect>`` with ``class`` containing ``bar``
or a ``data-bar`` attribute): every bar must have an accessible name
(``<title>`` child, ``aria-label``, or ``data-label``) and a numeric
``data-value``; bar names must be unique. Plain rects (background
panels, heatmap cells) are not bars and do not trigger these rules.

Usage:
    python3 tools/svg_a11y_check.py [FILE.svg ... | DIR ...] [--json]
Default roots: ``runs/`` ``assets/`` ``site/``.
Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOTS = ("runs", "assets", "site")


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _is_bar(rect):
    classes = (rect.get("class") or "").split()
    return ("bar" in classes or "data-bar" in rect.attrib
            or rect.get("data-chart-type") == "bar")


def _bar_name(rect):
    title = next((c for c in rect if _local(c.tag) == "title"), None)
    if title is not None and (title.text or "").strip():
        return title.text.strip()
    for attr in ("aria-label", "data-label"):
        if (rect.get(attr) or "").strip():
            return rect.get(attr).strip()
    return ""


def check_root(root):
    """Return [(check, problem)] for root-level accessibility rules."""
    if _local(root.tag) != "svg":
        return [("root", f"root element is <{_local(root.tag)}>, not <svg>")]
    failures = []
    if root.get("role") != "img":
        failures.append(("role", f'root role={root.get("role")!r}, want "img"'))
    viewbox = root.get("viewBox")
    try:
        parts = [float(p) for p in (viewbox or "").split()]
        if len(parts) != 4 or not all(math.isfinite(p) for p in parts) \
                or parts[2] <= 0 or parts[3] <= 0:
            raise ValueError
    except ValueError:
        failures.append(("viewBox", f"viewBox={viewbox!r}, want 4 finite numbers, width/height > 0"))
    title = next((c for c in root if _local(c.tag) == "title"), None)
    has_title = title is not None and bool((title.text or "").strip())
    if not has_title and not (root.get("aria-label") or "").strip():
        failures.append(("name", "no non-empty <title> or aria-label"))
    if any(_local(e.tag) == "script" for e in root.iter()):
        failures.append(("script", "inline <script> present"))
    return failures


def check_bars(root):
    """Return [(check, problem)] for declared bars, or [] if none."""
    bars, seen_ids = [], set()

    def _add(rect):
        if id(rect) not in seen_ids:
            seen_ids.add(id(rect))
            bars.append(rect)

    for elem in root.iter():
        if _local(elem.tag) == "g" and "bars" in (elem.get("class") or "").split():
            for child in elem:
                if _local(child.tag) == "rect":
                    _add(child)
        elif _local(elem.tag) == "rect" and _is_bar(elem):
            _add(elem)
    if not bars and root.get("data-chart-type") == "bar":
        bars = [e for e in root.iter() if _local(e.tag) == "rect"]
    if not bars:
        return []
    failures, seen = [], {}
    for index, bar in enumerate(bars):
        name = _bar_name(bar)
        if not name:
            failures.append(("bar-name", f"bar #{index} has no <title>, aria-label, or data-label"))
        elif name in seen:
            failures.append(("bar-name", f"duplicate bar name {name!r} (bars #{seen[name]} and #{index})"))
        else:
            seen[name] = index
        try:
            float(bar.get("data-value"))
        except (TypeError, ValueError):
            failures.append(("bar-value", f"bar {name or '#' + str(index)} has no numeric data-value"))
    return failures


def check_tree(root):
    """All failures for one parsed SVG tree."""
    return check_root(root) + check_bars(root)


def check_text(text):
    """Return [(check, problem)] for one SVG document's text."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return [("xml", f"not well-formed XML: {exc}")]
    return check_tree(root)


def check_file(path):
    """Return [(check, problem)] for one SVG file."""
    try:
        return check_tree(ET.parse(path).getroot())
    except ET.ParseError as exc:
        return [("xml", f"not well-formed XML: {exc}")]
    except OSError as exc:
        return [("io", str(exc))]


def collect_files(paths):
    """Expand files/dirs (``*.svg`` under dirs) to a sorted file list."""
    files = []
    for path in paths:
        p = Path(path)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.svg")))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(str(path))
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", help="SVG files/dirs (default: runs/ assets/ site/)")
    ap.add_argument("--json", action="store_true", help="emit JSON rows")
    args = ap.parse_args(argv)
    try:
        files = collect_files(args.paths or [REPO / r for r in DEFAULT_ROOTS])
    except FileNotFoundError as exc:
        print(f"svg_a11y_check: {exc}", file=sys.stderr)
        return 2
    rows = []
    for path in files:
        for check, problem in check_file(path):
            rows.append({"file": str(path), "check": check, "problem": problem})
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f"{row['file']}: [{row['check']}] {row['problem']}")
        print(f"{len(rows)} issue(s) across {len(files)} SVG(s)")
    return 1 if rows else 0


if __name__ == "__main__":
    raise SystemExit(main())
