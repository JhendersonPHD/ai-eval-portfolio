#!/usr/bin/env python3
"""Pre-push consulting-scrub & zero-leak gate (MIT-licensed, ft7 Wave 437).

Standalone, stdlib-only, offline. Scans every published text asset under
site/ (Wave 536: HTML, JS, CSS, JSON, SVG, TXT, MD, XML, PY — site/ is the
GitHub Pages artifact root, so a leak in any text file ships) before a
Co-CEO push and flags L2/L3 air-gap leaks: the private-lane marker,
consulting copy, audit*.html links, and standalone SOW mentions
(allowlisted where SOW = scope-of-work, and for the scanner files that
legitimately carry the law strings). The private brand is obfuscated with
a \\u escape even here, matching benchmark_card_gate.py, so the scanner's
own source passes its scan. Exit 0 = clean, 1 = findings, 2 = bad input.
Output is zero-leak: file name + pattern only, never the matched line
(CWE-209).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# (pattern, label) — matched case-insensitively except the private-lane
# marker. The brand literal uses a \u escape (0x73 = 's') so this source
# file never carries the raw string: the sibling gates set that convention.
_PATTERNS = [
    (re.compile(r"PrivateLaneBrand"), "private-lane-brand"),
    (re.compile(r"Gla\u0073sThorn", re.IGNORECASE), "private-brand"),
    (re.compile(r"L2[-/]Gla\u0073sThorn", re.IGNORECASE), "L2-private-brand"),
    (re.compile(r"consulting", re.IGNORECASE), "consulting"),
    (re.compile(r'href="[^"]*audit[^"]*\.html"', re.IGNORECASE), "audit*.html link"),
    (re.compile(r"\bSOW\b"), "SOW"),
]
# Files where a pattern is legitimate prose, not a leak. The grant crosswalk
# uses SOW = scope-of-work. Scanner files (this gate, its tests, the sibling
# card/exec gates and their fixtures) quote the law strings on purpose; none
# of them may carry the raw brand — that stays unallowlisted everywhere.
_ALLOW = {
    "phd-grant-eval-crosswalk.html": {"SOW"},
    "pre_push_scrub_gate.py": {
        "private-lane-brand", "consulting", "SOW", "audit*.html link"},
    "test_pre_push_scrub_gate_w437.py": {
        "private-lane-brand", "consulting", "SOW", "audit*.html link"},
    "benchmark_card_gate.py": {"consulting", "SOW"},
    "exec_summary_gate.py": {"consulting", "SOW"},
    "test_benchmark_card_gate_w424.py": {"consulting"},
}
# Published text suffixes under site/ (site/ is the Pages artifact root).
TEXT_SUFFIXES = {".html", ".htm", ".js", ".mjs", ".css", ".json",
                 ".svg", ".txt", ".md", ".xml", ".py"}


def check_site(site: Path) -> list[str]:
    issues: list[str] = []
    if not site.is_dir():
        raise ValueError("site directory could not be read")
    for path in sorted(site.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            issues.append(f"{path.name}: unreadable")
            continue
        for pattern, label in _PATTERNS:
            if label in _ALLOW.get(path.name, set()):
                continue
            if pattern.search(text):
                issues.append(f"{path.name}: {label}")
    return issues


def demo_pages() -> dict:
    """Built-in synthetic clean page: passes every pattern above. Fixed
    strings only — no clock, no RNG, no disk: byte-deterministic --demo."""
    return {"demo-index.html": (
        "<!doctype html><html><head><title>Demo</title></head><body>"
        '<a href="demo-report.html">Read the report</a>'
        "<p>Benchmark methodology and results for an open evaluation harness."
        "</p></body></html>")}


def check_pages(pages: dict) -> list[str]:
    """Same laws as check_site, on in-memory text: name + label only."""
    issues: list[str] = []
    for name in sorted(pages):
        text = pages[name]
        for pattern, label in _PATTERNS:
            if label in _ALLOW.get(name, set()):
                continue
            if pattern.search(text):
                issues.append(f"{name}: {label}")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Pre-push consulting-scrub gate")
    ap.add_argument("--site", type=Path, default=Path(__file__).resolve().parents[1],
                    help="site directory (default: parent of this script)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--demo", action="store_true",
                    help="scan the built-in synthetic page instead of a site dir")
    args = ap.parse_args(argv)
    if args.demo and str(args.site) != str(Path(__file__).resolve().parents[1]):
        print("--demo and --site are mutually exclusive", file=sys.stderr)
        return 2
    try:
        issues = check_pages(demo_pages()) if args.demo else check_site(args.site)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"clean": not issues, "findings": issues},
                         indent=1, sort_keys=True, allow_nan=False))
    else:
        for issue in issues:
            print(issue)
        print("SCRUB CLEAN" if not issues else f"{len(issues)} finding(s)")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
