#!/usr/bin/env python3
"""Heading outline audit for site pages (stdlib HTMLParser only).

Rules: exactly one <h1>; no level skips (h1 -> h3); no empty headings
(whitespace-only text); when an exec-summary section exists it sits
after the <h1> and before the first <h2> (readers get the BLUF before
the detail). page.html is the bare shell template and is exempt.

Usage: python3 scripts/check_heading_outline.py [--root DIR]
        [--pages NAME ...] [--json]
Exit 0 when every page is clean, 1 otherwise.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

EXEMPT = {"page.html"}
_HEADINGS = {f"h{n}" for n in range(1, 7)}


class _OutlineParser(HTMLParser):
    """Collect (level, line, text) for every heading, in document order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []          # (level, line, text)
        self._open = None           # [level, line, chunks]
        self.exec_summary_line = None

    def handle_starttag(self, tag, attrs):
        if tag in _HEADINGS and self._open is None:
            self._open = [int(tag[1]), self.getpos(), []]
        elif tag == "section" and self.exec_summary_line is None and \
                dict(attrs).get("class", "").find("exec-summary") >= 0:
            self.exec_summary_line = self.getpos()

    def handle_data(self, data):
        if self._open is not None:
            self._open[2].append(data)

    def handle_endtag(self, tag):
        if self._open is not None and tag == f"h{self._open[0]}":
            self.headings.append((self._open[0], self._open[1],
                                  "".join(self._open[2]).strip()))
            self._open = None


def parse_headings(text):
    """Return [(level, line, text), ...] for every heading in ``text``."""
    parser = _OutlineParser()
    parser.feed(text)
    parser.close()
    if parser._open is not None:  # unclosed heading: still counts
        parser.headings.append((parser._open[0], parser._open[1],
                                "".join(parser._open[2]).strip()))
    return parser.headings, parser.exec_summary_line


def check_page(text):
    """Return outline issue strings for one page (empty list = clean)."""
    headings, exec_line = parse_headings(text)
    issues = []
    h1_count = sum(1 for lvl, _, _ in headings if lvl == 1)
    if h1_count != 1:
        issues.append(f"h1 count is {h1_count}, expected exactly 1")
    for (prev, _, _), (cur, pos, _) in zip(headings, headings[1:]):
        if cur > prev + 1:
            issues.append(f"heading level skip: h{prev} -> h{cur} (line {pos[0]})")
    for level, pos, body in headings:
        if not body:
            issues.append(f"empty heading: h{level} (line {pos[0]})")
    if exec_line is not None:
        h1_lines = [line for lvl, line, _ in headings if lvl == 1]
        h2_lines = [line for lvl, line, _ in headings if lvl == 2]
        if not h1_lines or exec_line < h1_lines[0]:
            issues.append("exec-summary appears before the <h1>")
        if h2_lines and exec_line > h2_lines[0]:
            issues.append("exec-summary appears after the first <h2>")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=Path(__file__).resolve().parents[1] / "site")
    ap.add_argument("--pages", nargs="*", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    files = sorted(root.rglob("*.html")) if not args.pages \
        else [root / p for p in args.pages]
    results = {}
    for f in files:
        if f.name in EXEMPT or not f.exists():
            continue
        issues = check_page(f.read_text(encoding="utf-8", errors="ignore"))
        if issues:
            results[str(f)] = issues
    if args.json:
        print(json.dumps(results, indent=1))
    else:
        for name, issues in results.items():
            print(f"OUTLINE {name}: {issues}")
        print(f"checked {len(files)} page(s), {len(results)} with outline issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
