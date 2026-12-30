#!/usr/bin/env python3
"""Snippet <-> footnote alignment (Wave 607). Stdlib only.

check_benchmark_card.py proves the 4 audit-90s cards match each other.
This proves each page's *Expect* line and its *Footnote* agree with each
other, and that every command in the snippet names a file that exists
relative to the ai-eval-portfolio root (third command: ../build/).
Scans the 4 audit-90s pages + standalone recruiter-benchmark-card.html.
Exit 0 = aligned, 1 = drift.
"""
import argparse, re, sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
      "recruiter-pack.html", "eval-reproduction-guide.html"]
EXPECT_PINNED = re.compile(r"(\d+) passed \(0 failed")
FOOT_PINNED = re.compile(r"Footnote: (\d+) is the pinned offline-check subset verified (\d{4}-\d{2}-\d{2})")
COLLECT = re.compile(r"\(([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})\)")
COMMANDS = ["run_all_benchmarks.py", "../build/preflight_publish_audit.py"]

def check_page(text, root):
    issues = []
    exp = EXPECT_PINNED.search(text)
    foot = FOOT_PINNED.search(text)
    coll = COLLECT.search(text)
    if not exp: issues.append("Expect pinned count missing")
    if not foot: issues.append("Footnote pinned count/date missing")
    if not coll: issues.append("Footnote collect count/date missing")
    if exp and foot and exp.group(1) != foot.group(1):
        issues.append(f"Expect {exp.group(1)} passed != Footnote pinned {foot.group(1)}")
    if foot and coll and foot.group(2) != coll.group(3):
        issues.append(f"pinned verified {foot.group(2)} != collect measured {coll.group(3)}")
    for cmd in COMMANDS:
        if not (Path(root) / cmd).is_file():
            issues.append(f"command target missing: {cmd}")
    return issues

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    rc = 0
    for name in PAGES:
        p = Path(args.root) / "site" / name
        issues = check_page(p.read_text(encoding="utf-8"), args.root) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "DRIFT ") + f"site/{name}" + ("" if not issues else ": " + "; ".join(issues)))
        rc = rc or bool(issues)
    return rc

if __name__ == "__main__":
    sys.exit(main())
