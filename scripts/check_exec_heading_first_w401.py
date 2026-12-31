#!/usr/bin/env python3
"""ft7 Wave 401 — exec heading first; scroll wrappers open with a table.

Distinct from W394 (digit lead), W399 (label order), W396 (no bare
tables): (1) every audit-90s exec-summary must open with exactly one
heading, an <h2> (the page's single <h1> stays in the hero), before
any paragraph — a buried heading hides the section from screen
readers; (2) every scroll wrapper (.tw / *-table-wrap /
*-table-scroll) on the 5 pages must open with a <table> as its
first child, so the scroll region is the table, not a spacer.
Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
EXEC_RE = re.compile(r'<section class="exec-summary"[^>]*>(.*?)</section>', re.S)
WRAP_RE = re.compile(r'<div\b[^>]*class="[^"]*(?:\btw\b|-table-wrap|-table-scroll)[^"]*"[^>]*>(.{0,200})', re.S)


def check_page(text: str) -> list[str]:
    issues = []
    m = EXEC_RE.search(text)
    if not m:
        issues.append("no <section class=exec-summary>")
    else:
        inner = m.group(1).lstrip()
        # Layout wrappers (<div class="wrap">) may precede the heading.
        while inner.startswith("<div"):
            inner = re.sub(r"^<div\b[^>]*>", "", inner, count=1).lstrip()
        headings = re.findall(r"<(h[1-6])\b", inner)
        if len(headings) != 1 or headings[0] != "h2":
            issues.append(f"exec-summary must have exactly one <h2> heading, found {headings}")
        elif not inner.startswith("<h2"):
            issues.append("exec-summary heading must be the first element (before any <p>)")
    for tail in WRAP_RE.findall(text):
        if not re.match(r"\s*<table\b", tail):
            issues.append(f"scroll wrapper does not open with <table>: {tail[:60].strip()!r}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"no such root: {root}", file=sys.stderr)
        return 2
    rc = 0
    for name in PAGES:
        p = root / "site" / name
        issues = check_page(p.read_text(encoding="utf-8")) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "DRIFT ") + f"site/{name}")
        for i in issues:
            print(f"  - {i}")
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
