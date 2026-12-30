#!/usr/bin/env python3
"""Wave 298: heading outline audit for site pages.

Rules: exactly one <h1>; no level skips (h1 -> h3); when an
exec-summary section exists it sits after the <h1> and before the
first <h2> (readers get the BLUF before the detail). page.html is
the bare shell template and is exempt. Stdlib only."""
import argparse
import json
import re
import sys
from pathlib import Path

EXEMPT = {"page.html"}
HEAD_RE = re.compile(r"<h([1-6])[\s>]")


def check_page(text):
    issues = []
    levels = [int(m) for m in HEAD_RE.findall(text)]
    if levels.count(1) != 1:
        issues.append(f"h1 count is {levels.count(1)}, expected exactly 1")
    for prev, cur in zip(levels, levels[1:]):
        if cur > prev + 1:
            issues.append(f"heading level skip: h{prev} -> h{cur}")
    m = re.search(r'<section class="exec-summary"', text)
    if m:
        h1 = text.find("<h1")
        h2 = text.find("<h2")
        if h1 == -1 or m.start() < h1:
            issues.append("exec-summary appears before the <h1>")
        if h2 != -1 and m.start() > h2:
            issues.append("exec-summary appears after the first <h2>")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=Path(__file__).resolve().parents[1] / "site")
    ap.add_argument("--pages", nargs="*", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    files = sorted(root.glob("*.html"))
    if args.pages:
        files = [root / p for p in args.pages]
    results = {}
    for f in files:
        if f.name in EXEMPT or not f.exists():
            continue
        issues = check_page(f.read_text(encoding="utf-8", errors="ignore"))
        if issues:
            results[f.name] = issues
    if args.json:
        print(json.dumps(results, indent=1))
    else:
        for name, issues in results.items():
            print(f"OUTLINE {name}: {issues}")
        print(f"checked {len(files)} page(s), {len(results)} with outline issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
