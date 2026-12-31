#!/usr/bin/env python3
"""OpenGraph preview audit (zero-dep, stdlib HTMLParser only).

Per ``site/**/*.html`` (``page.html`` fixture excluded): og:title,
og:description, og:type, og:url, and canonical link must all be present
and non-empty; og:type must be ``website`` or ``article``; og:url must
equal the canonical href; og:title must be a prefix of ``<title>``
(og titles are the short form of the page title). Duplicate og
properties are flagged.

Usage: python3 scripts/check_og_tags.py [FILE ...] [--json]
Default: site/**/*.html. Exit 0 clean, 1 drift, 2 bad input.
"""
import argparse
import html
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

EXCLUDED_NAME = "page.html"
_REQUIRED = ("og:title", "og:description", "og:type", "og:url")
_TYPES = {"website", "article"}


class _MetaParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.title, self.canonical = {}, None, None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("property", "").startswith("og:"):
            self.meta.setdefault(attrs["property"], []).append(
                attrs.get("content", ""))
        elif tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href", "")
        elif tag == "title":
            self._in_title = True

    def handle_data(self, data):
        if self._in_title:
            self.title = (self.title or "") + data

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False


def check_text(text, name="<page>"):
    """Return issue strings for one page's HTML."""
    parser = _MetaParser()
    parser.feed(text)
    issues = []
    for prop in _REQUIRED:
        values = parser.meta.get(prop, [])
        if not values:
            issues.append(f"{name}: missing {prop}")
        elif len(values) > 1:
            issues.append(f"{name}: duplicate {prop} ({len(values)}x)")
        elif not values[0].strip():
            issues.append(f"{name}: empty {prop}")
    if not parser.canonical or not parser.canonical.strip():
        issues.append(f"{name}: missing canonical link")
    og_type = (parser.meta.get("og:type") or [""])[0].strip()
    if og_type and og_type not in _TYPES:
        issues.append(f"{name}: og:type {og_type!r} not in {sorted(_TYPES)}")
    og_url = (parser.meta.get("og:url") or [""])[0].strip()
    if og_url and parser.canonical and og_url != parser.canonical.strip():
        issues.append(f"{name}: og:url {og_url} != canonical "
                      f"{parser.canonical.strip()}")
    og_title = (parser.meta.get("og:title") or [""])[0].strip()
    if og_title and parser.title:
        title = html.unescape(parser.title).strip()
        if not title.startswith(html.unescape(og_title)):
            issues.append(f"{name}: og:title {og_title!r} is not a prefix "
                          f"of <title> {title[:60]!r}")
    return issues


def discover(root):
    return sorted(p for p in root.rglob("*.html")
                  if p.is_file() and p.name != EXCLUDED_NAME
                  and "__pycache__" not in p.parts)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    files = args.files or discover(repo / "site")
    if not files:
        print("error: no pages found", file=sys.stderr)
        return 2
    all_issues = []
    for path in files:
        all_issues.extend(check_text(
            path.read_text(encoding="utf-8", errors="replace"), path.name))
    if args.json:
        print(json.dumps({"pages": len(files), "issues": all_issues},
                         indent=2))
    elif all_issues:
        for issue in all_issues:
            print(issue)
        print(f"checked {len(files)} pages, {len(all_issues)} issues")
    else:
        print(f"checked {len(files)} pages, 0 issues")
    return 1 if all_issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
