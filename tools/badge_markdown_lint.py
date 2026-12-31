#!/usr/bin/env python3
"""Offline checker for Markdown badge blocks (stdlib only).

A badge is an image ``![alt](src)`` — bare, or wrapped in a link
``[![alt](src)](href)``. Checks, per badge:

* alt text present and non-empty (screen readers see nothing else);
* image source present and non-empty;
* linked badges have a non-empty href; bare images are flagged when
  ``--require-links`` is set (badges usually link to their source);
* relative image sources resolve to a file next to the Markdown file
  (offline: no network fetch, external ``http(s)://`` sources skipped).

Usage: python3 tools/badge_markdown_lint.py FILE.md [...] [--root DIR]
        [--require-links] [--json]
Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

# [![alt](src)](href)  or  ![alt](src)   — titles in (...) ignored.
_BADGE = re.compile(
    r"\[!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)\]\(|"
    r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def find_badges(text):
    """Return badge dicts {alt, src, href, line} in document order."""
    badges = []
    for match in _BADGE.finditer(text):
        if match.group(1) is not None:  # linked form
            alt, src = match.group(1), match.group(2)
            href = text[match.end():].split(")", 1)[0].strip()
        else:
            alt, src, href = match.group(3), match.group(4), None
        badges.append({"alt": alt, "src": src, "href": href,
                       "line": text.count("\n", 0, match.start()) + 1})
    return badges


def lint_badges(badges, md_path, require_links=False):
    """Return issue strings for badges in one Markdown file."""
    issues = []
    base = Path(md_path).parent
    for badge in badges:
        where = f"line {badge['line']}"
        if not badge["alt"].strip():
            issues.append(f"{where}: badge has empty alt text "
                          f"({badge['src']})")
        if not badge["src"].strip():
            issues.append(f"{where}: badge has empty image source")
        if badge["href"] is not None:
            if not badge["href"].strip():
                issues.append(f"{where}: linked badge has empty href "
                              f"({badge['src']})")
        elif require_links:
            issues.append(f"{where}: bare badge not wrapped in a link "
                          f"({badge['src']})")
        src = badge["src"].strip()
        if src and not src.startswith(("http://", "https://", "data:",
                                       "#", "/")):
            if not (base / src).is_file():
                issues.append(f"{where}: local badge image not found: "
                              f"{src}")
    return issues


def lint_text(text, md_path, require_links=False):
    """Return issue strings for one Markdown document's text."""
    return lint_badges(find_badges(text), md_path, require_links)


def lint_roots(roots, require_links=False):
    """Return (rows, issues) for files under ``roots``."""
    rows, issues = [], []
    for root in roots:
        files = [root] if root.is_file() else sorted(root.rglob("*.md"))
        for path in files:
            file_issues = lint_text(
                path.read_text(encoding="utf-8", errors="replace"),
                path, require_links)
            if file_issues:
                rows.append({"file": str(path), "issues": file_issues})
                issues.extend(f"{path}: {issue}" for issue in file_issues)
    return rows, issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path, help=".md files")
    ap.add_argument("--root", type=Path, action="append", default=[],
                    help="directory scanned recursively for *.md")
    ap.add_argument("--require-links", action="store_true",
                    help="flag bare (unlinked) badge images")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    roots = list(args.files) + list(args.root)
    if not roots:
        ap.error("give at least one FILE or --root DIR")
    for root in roots:
        if not root.exists():
            print(f"error: root not found: {root}", file=sys.stderr)
            return 2
    rows, issues = lint_roots(roots, args.require_links)
    if args.json:
        print(json.dumps({"files_with_issues": len(rows),
                          "issues": issues, "rows": rows}, indent=2))
    elif issues:
        for issue in issues:
            print(issue)
        print(f"checked {len(roots)} root(s), {len(rows)} file(s) with "
              f"issues, {len(issues)} issues")
    else:
        print(f"checked {len(roots)} root(s), 0 issues")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
