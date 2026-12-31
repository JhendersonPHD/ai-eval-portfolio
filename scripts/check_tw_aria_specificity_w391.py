#!/usr/bin/env python3
"""ft7 Wave 391 — .tw scrollport aria-label specificity.

Every <div class="tw"> wrapping a <table> on the 5 audit-90s pages must
be keyboard-focusable (tabindex="0"), a labelled region, and carry a
*specific* aria-label: >=20 chars, not a generic placeholder, and unique
within the page (duplicate landmarks are ambiguous for screen readers).
Distinct from W387 (wrap region presence) and W360 (scroll indicators).
Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
GENERIC = {"scrollable table", "table", "table, scroll horizontally on small screens",
           "scrollable", "table, scrollable"}
TW_RE = re.compile(r'<div class="[^"]*\btw\b[^"]*"([^>]*)>(.*?)</table>', re.S)


def check_page(text: str) -> list[str]:
    issues, seen = [], {}
    for attrs, body in TW_RE.findall(text):
        if "<table" not in body and not body.lstrip().startswith("<table"):
            continue
        if 'tabindex="0"' not in attrs:
            issues.append("tw wrapper missing tabindex=0")
        if 'role="region"' not in attrs:
            issues.append("tw wrapper missing role=region")
        m = re.search(r'aria-label="([^"]*)"', attrs)
        if not m:
            issues.append("tw wrapper missing aria-label")
            continue
        label = m.group(1).strip()
        if len(label) < 20 or label.lower() in GENERIC:
            issues.append(f"generic tw aria-label: {label!r}")
        if label in seen:
            issues.append(f"duplicate tw aria-label: {label!r}")
        seen[label] = seen.get(label, 0) + 1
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
