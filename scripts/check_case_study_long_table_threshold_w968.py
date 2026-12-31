#!/usr/bin/env python3
"""Case-study long-table threshold (Wave 968).

Distinct from W934 (>=11 rows must be flagged): the flag is exact —
a .tw wrapper carries data-long-table="1" iff its table has >=10 body
rows (total <tr> minus the header row), and every .tw wrapper carries
an aria-label. The 10-row unified-kv table is flagged in practice;
the >=11 test left 10-row tables unpinned.
Exit 0 clean, 1 drift.
"""
from __future__ import annotations

import argparse, re, sys
from pathlib import Path

THRESHOLD = 10
TW_RE = re.compile(r'<div class="tw"([^>]*)>(.*?)</table>', re.S)


def check_page(text: str) -> list[str]:
    issues = []
    for attrs, body in TW_RE.findall(text):
        rows = len(re.findall(r"<tr", body)) - 1
        flagged = 'data-long-table="1"' in attrs
        if rows >= THRESHOLD and not flagged:
            issues.append(f"{rows}-row table missing data-long-table")
        if rows < THRESHOLD and flagged:
            issues.append(f"{rows}-row table over-flagged data-long-table")
        if "aria-label=" not in attrs:
            issues.append(f"{rows}-row table wrapper missing aria-label")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    pages = sorted((Path(args.root) / "site" / "case-studies").glob("*.html"))
    bad = False
    for p in pages:
        issues = check_page(p.read_text(encoding="utf-8", errors="ignore"))
        print(f"{p.name}: {'OK' if not issues else '; '.join(issues)}")
        bad |= bool(issues)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
