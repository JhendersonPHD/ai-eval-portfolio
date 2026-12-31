#!/usr/bin/env python3
"""Recruiter benchmark-card drift checker (stdlib only).

The 4 recruiter-facing pages (index, proof-matrix, recruiter-pack,
eval-reproduction-guide) each carry the same "Audit Me in 90 Seconds"
card: a 3-command snippet, an Expect line, and a footnote stating how
many tests bare `pytest -q` collects. Hand-editing 4 copies drifts
silently. This CLI extracts all three fields from every page and
fails when any page disagrees with the others.

Usage:
    python3 tools/benchmark_card.py [--root DIR] [--json]

Exit 0 = all pages agree; 1 = drift / missing field / missing page.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")

_EXPECT_RE = re.compile(r"(\d+) passed \(0 failed, 0 network calls\)")
_FOOTNOTE_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests")
_COPY_RE = re.compile(r'data-copy-cmd="([^"]*)"')


def extract_card(page_text: str) -> dict:
    """Extract Expect count, footnote counts, and first copy snippet."""
    expect = _EXPECT_RE.search(page_text)
    footnote = _FOOTNOTE_RE.search(page_text)
    copy = _COPY_RE.search(page_text)
    return {
        "expect_passed": int(expect.group(1)) if expect else None,
        "footnote_tests": footnote.group(1) if footnote else None,
        "footnote_matcher": int(footnote.group(2)) if footnote else None,
        "snippet": html.unescape(copy.group(1)) if copy else None,
    }


def check_pages(root: Path) -> dict:
    """Return per-page cards plus a list of drift problems."""
    cards = {}
    for name in PAGES:
        path = root / "site" / name
        if not path.is_file():
            cards[name] = None
        else:
            cards[name] = extract_card(path.read_text(encoding="utf-8", errors="ignore"))
    problems = []
    for name, card in cards.items():
        if card is None:
            problems.append(f"{name}: missing file")
            continue
        for field in ("expect_passed", "footnote_tests", "footnote_matcher", "snippet"):
            if card[field] is None:
                problems.append(f"{name}: missing {field}")
    present = [c for c in cards.values() if c]
    for field in ("expect_passed", "footnote_tests", "footnote_matcher", "snippet"):
        values = {c[field] for c in present if c[field] is not None}
        if len(values) > 1:
            problems.append(f"{field} drift: {sorted(map(str, values))}")
    return {"cards": cards, "problems": problems}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = check_pages(args.root)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for name, card in result["cards"].items():
            print(f"{name}: {card}")
        for problem in result["problems"]:
            print(f"DRIFT: {problem}")
        print("OK: benchmark cards agree" if not result["problems"] else "FAIL: benchmark card drift")
    return 0 if not result["problems"] else 1


if __name__ == "__main__":
    sys.exit(main())
