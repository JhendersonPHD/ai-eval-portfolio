#!/usr/bin/env python3
"""Audit portfolio SVGs for accessibility basics (stdlib XML only).

Every scanned SVG must have, on its root <svg> element:
  role="img"        exposed to assistive tech as an image
  viewBox           4 numeric parts (min-x, min-y, width, height)
  accessible name   a non-empty <title> child OR a non-empty aria-label
  no <script>       no inline script elements anywhere in the tree

Usage: python3 scripts/check_svg_a11y.py [root ...] [--json]
Default roots: runs/ assets/ site/ (projects/ charts are generated
artifacts and scanned only when passed explicitly).
Exit 0 when every SVG passes, 1 otherwise.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

DEFAULT_ROOTS = ("runs", "assets", "site")
NS = "{http://www.w3.org/2000/svg}"


def localname(tag):
    return tag.rsplit("}", 1)[-1]


def check_svg(path):
    """Return list of (check, problem) failures for one SVG file."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        return [("xml", f"not well-formed XML: {exc}")]
    if localname(root.tag) != "svg":
        return [("root", f"root element is <{localname(root.tag)}>, not <svg>")]
    failures = []
    if root.get("role") != "img":
        failures.append(("role", f'root role={root.get("role")!r}, want "img"'))
    viewbox = root.get("viewBox")
    parts = viewbox.split() if viewbox else []
    try:
        [float(p) for p in parts]
        ok = len(parts) == 4
    except ValueError:
        ok = False
    if not ok:
        failures.append(("viewBox", f"viewBox={viewbox!r}, want 4 numbers"))
    title = next((c for c in root if localname(c.tag) == "title"), None)
    has_title = title is not None and bool((title.text or "").strip())
    if not has_title and not (root.get("aria-label") or "").strip():
        failures.append(("name", "no non-empty <title> or aria-label"))
    if any(localname(el.tag) == "script" for el in root.iter()):
        failures.append(("script", "inline <script> element present"))
    return failures


def scan(roots):
    results = {}
    for root in roots:
        for path in sorted(Path(root).rglob("*.svg")):
            if ".git" not in path.parts:
                results[str(path)] = check_svg(path)
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("roots", nargs="*", default=list(DEFAULT_ROOTS))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    results = scan(args.roots)
    bad = {k: v for k, v in results.items() if v}
    if args.json:
        print(json.dumps({"checked": len(results), "broken": bad}, indent=2))
    else:
        print(f"SVGs checked: {len(results)}")
        for path, failures in sorted(bad.items()):
            for check, problem in failures:
                print(f"  {path}: {check}: {problem}")
        print(f"BROKEN ({len(bad)}): "
              + ("all SVGs have role=img, viewBox, accessible name, no scripts"
                 if not bad else "see failures above"))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
