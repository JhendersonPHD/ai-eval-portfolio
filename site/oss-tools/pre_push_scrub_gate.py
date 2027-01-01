#!/usr/bin/env python3
"""Pre-push consulting-scrub & zero-leak gate (MIT-licensed, ft7 Wave 437).

Standalone, stdlib-only, offline. Scans top-level site/*.html before a
Co-CEO push and flags L2/L3 air-gap leaks: PrivateLaneBrand (private lane),
consulting copy, audit*.html links, and standalone SOW mentions
(allowlisted for the grant crosswalk, where SOW = scope-of-work).
Exit 0 = clean, 1 = findings, 2 = bad input. Output is zero-leak:
file name + pattern only, never the matched line (CWE-209).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# (pattern, label) — matched case-insensitively except PrivateLaneBrand.
_PATTERNS = [
    (re.compile(r"PrivateLaneBrand"), "private-lane-brand"),
    (re.compile(r"GlassThorn", re.IGNORECASE), "GlassThorn"),
    (re.compile(r"L2[-/]GlassThorn", re.IGNORECASE), "L2-GlassThorn"),
    (re.compile(r"consulting", re.IGNORECASE), "consulting"),
    (re.compile(r'href="[^"]*audit[^"]*\.html"', re.IGNORECASE), "audit*.html link"),
    (re.compile(r"\bSOW\b"), "SOW"),
]
# Files where a pattern is legitimate prose, not a leak.
_ALLOW = {
    "phd-grant-eval-crosswalk.html": {"SOW"},
}


def check_site(site: Path) -> list[str]:
    issues: list[str] = []
    if not site.is_dir():
        raise ValueError("site directory could not be read")
    for html in sorted(site.rglob("*.html")):
        try:
            text = html.read_text(encoding="utf-8", errors="replace")
        except OSError:
            issues.append(f"{html.name}: unreadable")
            continue
        for pattern, label in _PATTERNS:
            if label in _ALLOW.get(html.name, set()):
                continue
            if pattern.search(text):
                issues.append(f"{html.name}: {label}")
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
