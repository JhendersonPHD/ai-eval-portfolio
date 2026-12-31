#!/usr/bin/env python3
"""Offline sitemap.xml emitter for the public showcase (pure Python).

Discovers shipped HTML pages under ``site/`` (excluding the 76-byte
``page.html`` CSS/SVG fixture and ``__pycache__``), and emits a
deterministic sitemap: URLs sorted by path, ``lastmod`` derived from
each file's mtime (UTC date, no wall clock, no network). Base URL
defaults to the canonical host used across the site.

Usage:
  python3 scripts/gen_sitemap_xml.py [--out site/sitemap.xml]
  python3 scripts/gen_sitemap_xml.py --check   # census vs existing sitemap
  python3 scripts/gen_sitemap_xml.py --stdout  # print, write nothing
Exit 0 ok, 1 drift (--check), 2 bad input.
"""
import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

DEFAULT_BASE_URL = "https://jonathonhendersonphd.com"
EXCLUDED_NAME = "page.html"
_LOC = re.compile(r"<loc>([^<]+)</loc>")


def discover(root):
    """Sorted relative paths of public HTML pages under root."""
    pages = []
    for path in sorted(root.rglob("*.html")):
        if not path.is_file() or path.name == EXCLUDED_NAME:
            continue
        if "__pycache__" in path.parts:
            continue
        pages.append(str(path.relative_to(root)))
    return sorted(pages)


def lastmod_for(path):
    """UTC date (YYYY-MM-DD) of the file's mtime."""
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc) \
        .date().isoformat()

def _url_for(base, rel):
    """Public URL for a discovered page; the root page is the bare host."""
    return f"{base}/" if rel == "index.html" else f"{base}/{rel}"


def build_sitemap(root, base_url=DEFAULT_BASE_URL):
    """Return sitemap XML string for the pages discovered under root."""
    base = base_url.rstrip("/")
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for rel in discover(root):
        url = escape(_url_for(base, rel))
        lines.append("  <url>")
        lines.append(f"    <loc>{url}</loc>")
        lines.append(f"    <lastmod>{lastmod_for(root / rel)}</lastmod>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def existing_locs(path):
    """Set of <loc> values in an existing sitemap file."""
    try:
        return set(_LOC.findall(path.read_text(encoding="utf-8")))
    except OSError:
        return set()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=None,
                    help="site root (default: repo/site)")
    ap.add_argument("--out", type=Path, default=None,
                    help="sitemap path (default: <root>/sitemap.xml)")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--check", action="store_true",
                    help="compare discovered pages against existing sitemap")
    ap.add_argument("--stdout", action="store_true",
                    help="print sitemap to stdout, write nothing")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    root = (args.root or repo / "site").resolve()
    if not root.is_dir():
        return 2
    out = (args.out or root / "sitemap.xml").resolve()
    if args.check:
        base = args.base_url.rstrip("/")
        expected = {_url_for(base, rel) for rel in discover(root)}
        current = existing_locs(out)
        missing, extra = sorted(expected - current), sorted(current - expected)
        if missing or extra:
            for url in missing:
                print(f"missing from sitemap: {url}")
            for url in extra:
                print(f"extra in sitemap: {url}")
            print(f"sitemap census: {len(expected)} discovered, "
                  f"{len(current)} listed")
            return 1
        print(f"sitemap census: {len(expected)} pages, up to date")
        return 0
    xml = build_sitemap(root, args.base_url)
    if args.stdout:
        print(xml, end="")
        return 0
    out.write_text(xml, encoding="utf-8")
    print(f"wrote {out}: {len(discover(root))} pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
