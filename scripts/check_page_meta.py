#!/usr/bin/env python3
"""Static page meta-tag auditor (pure Python, stdlib HTMLParser only).

Every portfolio page must carry, in its head: a non-empty ``<title>``,
a non-empty ``<meta name="description">``, a ``<meta name="viewport">``
containing ``width=device-width``, and a valid ``lang`` on ``<html>``.
Length caps are deliberately absent: live titles/descriptions are long
by design (measured 2026-12-31: 95/138 titles > 60 chars, 102/138
descriptions > 160 chars), so presence + viewport sanity is the law.

``site/page.html`` is a 76-byte CSS/SVG fixture, never read (same
convention as check_button_type_attr.py and friends).

Usage: python3 scripts/check_page_meta.py [FILE ...] [--json]
Default: site/*.html (excluding page.html). Exit 0 clean, 1 drift.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

EXCLUDED_NAME = "page.html"
_LANG = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$")


class _HeadParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.lang_line = None
        self.title = None
        self.title_line = None
        self._in_title = False
        self.metas = {}  # name -> (content, line), first occurrence wins
        self.duplicates = []  # (name, line)

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "html" and self.lang_line is None:
            self.lang = d.get("lang")
            self.lang_line = self.getpos()[0]
        elif tag == "title" and self.title_line is None:
            self._in_title = True
            self.title_line = self.getpos()[0]
        elif tag == "meta":
            name = (d.get("name") or "").strip().lower()
            if name:
                if name in self.metas:
                    self.duplicates.append((name, self.getpos()[0]))
                else:
                    self.metas[name] = (d.get("content"), self.getpos()[0])

    def handle_data(self, data):
        if self._in_title:
            self.title = (self.title or "") + data

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False


def check_text(text):
    """Return issue strings (with 1-based line numbers) for HTML text."""
    parser = _HeadParser()
    parser.feed(text)
    parser.close()
    issues = []
    if parser.lang_line is None:
        issues.append("missing <html> tag (no lang)")
    elif not (parser.lang or "").strip():
        issues.append(f"line {parser.lang_line}: <html> missing lang")
    elif not _LANG.match(parser.lang.strip()):
        issues.append(f"line {parser.lang_line}: invalid lang {parser.lang!r}")
    if parser.title_line is None:
        issues.append("missing <title>")
    elif not (parser.title or "").strip():
        issues.append(f"line {parser.title_line}: empty <title>")
    for name, required in (("description", "non-empty description"),
                           ("viewport", "viewport")):
        if name not in parser.metas:
            issues.append(f"missing <meta name={name!r}>")
        else:
            content, line = parser.metas[name]
            if not (content or "").strip():
                issues.append(f"line {line}: empty <meta name={name!r}>")
            elif name == "viewport" and "width=device-width" not in content:
                issues.append(
                    f"line {line}: viewport lacks width=device-width: "
                    f"{content!r}")
    for name, line in parser.duplicates:
        if name in ("description", "viewport"):
            issues.append(f"line {line}: duplicate <meta name={name!r}>")
    return issues


def check_file(path):
    """Return issue strings for one HTML file (empty = clean)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [f"unreadable: {exc}"]
    return [f"{path}: {issue}" for issue in check_text(text)]


def discover(repo):
    return sorted(p for p in (repo / "site").glob("*.html")
                  if p.name != EXCLUDED_NAME)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path,
                    help="HTML files (default: site/*.html)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    files = args.files or discover(repo)
    results = {}
    for path in files:
        issues = check_file(path)
        if issues:
            results[str(path)] = issues
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for name, issues in sorted(results.items()):
            for issue in issues:
                print(f"  {issue}")
        print(f"checked {len(files)} page(s), {len(results)} with issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
