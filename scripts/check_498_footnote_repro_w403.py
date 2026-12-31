#!/usr/bin/env python3
"""ft7 Wave 403 — the 498 claim always carries its footnote + repro.

Distinct from W400 (copy lines visible) and W401 (exec h2 first):
any of the 5 showcase pages that prints the pinned test count
"498" must (1) define it with the footnote phrase "pinned
offline-check subset" and a "verified 2026-12-31" date, and
(2) show a <pre> containing "pytest" — the number is never
asserted without its definition and its reproduce command.
Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]


def check_page(text: str) -> list[str]:
    if "498" not in text:
        return []
    issues = []
    if "pinned offline-check subset" not in text:
        issues.append("498 printed without 'pinned offline-check subset' footnote")
    if "verified 2026-12-31" not in text:
        issues.append("498 printed without 'verified 2026-12-31' footnote date")
    pres = re.findall(r"<pre[^>]*>(.*?)</pre>", text, re.S)
    if not any("pytest" in p for p in pres):
        issues.append("498 printed without a <pre> containing pytest")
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
