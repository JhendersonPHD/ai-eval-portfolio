#!/usr/bin/env python3
"""W960: exec-summary lead must carry the number in sentence 1.

W321 requires a digit within the first 3 sentences; W960 tightens
the lead: the FIRST sentence itself must contain a digit, so a
recruiter skimming the first line sees the measured result, not a
qualitative setup. Checker-only (reports drift, never rewrites copy).
Stdlib only. Exit 0 = all leads quantified, 1 = drift.
"""
import argparse, html, re, sys
from pathlib import Path

EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)


def check_page(text):
    """Return issues for exec-summary blocks whose first sentence has no digit."""
    issues = []
    for m in EXEC_RE.finditer(text):
        plain = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0)))).strip()
        if not plain:
            continue
        first = re.split(r"(?<=[.!?])\s+", plain)[0]
        if not re.search(r"\d", first):
            issues.append("first sentence has no digit: " + first[:110])
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root) / "site"
    rc = 0
    for p in sorted(root.rglob("*.html")):
        issues = check_page(p.read_text(encoding="utf-8", errors="ignore"))
        if issues:
            print("DRIFT " + str(p.relative_to(root)) + ": " + "; ".join(issues))
            rc = 1
    print("checked", len(list(root.rglob("*.html"))), "pages")
    return rc


if __name__ == "__main__":
    sys.exit(main())
