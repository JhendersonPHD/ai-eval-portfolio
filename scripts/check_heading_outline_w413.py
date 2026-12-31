#!/usr/bin/env python3
"""ft7 Wave 413 — heading outline audit for the 5 showcase pages.

Distinct from W407 (Bottom-line lead size), W410 (Next rail), W404
(td pin): (1) exactly one <h1> per page; (2) heading levels never
skip (h1 -> h3 is a defect); (3) the exec-summary section's
aria-labelledby="exec" resolves to an <h2 id="exec"> inside it;
(4) no <h1> inside the exec-summary. Stdlib only. Exit 0/1/2.
"""
import argparse
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
HEADING_RE = re.compile(r"<h([1-6])\b[^>]*>", re.I)
EXEC_RE = re.compile(r'<section class="exec-summary"[^>]*>(.*?)</section>', re.S)


def check_page(text: str) -> list[str]:
    issues = []
    levels = [int(m.group(1)) for m in HEADING_RE.finditer(text)]
    if levels.count(1) != 1:
        issues.append(f"expected exactly one h1, found {levels.count(1)}")
    for prev, cur in zip(levels, levels[1:]):
        if cur > prev + 1:
            issues.append(f"heading level skip: h{prev} -> h{cur}")
            break
    m = EXEC_RE.search(text)
    if not m:
        issues.append("no <section class=exec-summary>")
    else:
        inner = m.group(1)
        if not re.search(r'<h2\b[^>]*\bid="exec"', inner, re.I):
            issues.append('exec-summary has no <h2 id="exec"> for aria-labelledby')
        if re.search(r"<h1\b", inner, re.I):
            issues.append("exec-summary contains an h1")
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
