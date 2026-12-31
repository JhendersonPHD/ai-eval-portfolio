#!/usr/bin/env python3
"""Footnote collect counts vs live `pytest --collect-only` (Wave 926).

The audit-90s Footnote on 5 pages claims bare `pytest -q` collects
`N in tests/ + M in matcher-bench/tests`. W607 checked the pinned
498 and the dates; nothing re-measured N/M, so the footnote drifted
26 tests stale (5,992 -> 6,018). This measures both scopes live and
compares every page's claim. Wave 437: exact equality red minutes after
every restamp (siblings add ~50 tests/6h; 6,317 stamped -> 6,269 live
inside one wave), so the staleness law now matches W562 —
claimed < live - GRACE is stale-low, claimed > live is inflated, GRACE
(default 120) absorbs sibling growth between stamp and check.
Exit 0 = aligned, 1 = drift.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
COLLECT = re.compile(
    r"collects more \(([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, "
    r"measured (\d{4}-\d{2}-\d{2})\)")
GRACE = 120  # same window as check_collect_census_live.py (W562)


def collect_count(root, scope):
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only",
                        "-q", scope], cwd=root, capture_output=True,
                       text=True, timeout=180)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    return int(m.group(1)) if m else None


def check(root, grace=GRACE):
    root = Path(root)
    live = {"tests/": collect_count(root, "tests/"),
            "matcher-bench/tests": collect_count(root, "matcher-bench/tests")}
    issues = []
    for name in PAGES:
        page = root / "site" / name
        text = page.read_text(encoding="utf-8")
        for m in COLLECT.finditer(text):
            claimed = (int(m.group(1).replace(",", "")),
                       int(m.group(2)), m.group(3))
            if live["tests/"] is None or live["matcher-bench/tests"] is None:
                issues.append(f"{name}: live collect failed")
            elif (claimed[0] + grace < live["tests/"]
                  or claimed[0] > live["tests/"]
                  or claimed[1] > live["matcher-bench/tests"]):
                issues.append(
                    f"{name}: footnote claims {claimed[0]:,} + {claimed[1]} "
                    f"(measured {claimed[2]}), live is "
                    f"{live['tests/']:,} + {live['matcher-bench/tests']}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--grace", type=int, default=GRACE)
    args = ap.parse_args(argv)
    issues = check(args.root, args.grace)
    for i in issues:
        print("DRIFT", i)
    print("FOOTNOTE_COUNTS_OK" if not issues else f"FOOTNOTE_COUNTS_DRIFT {len(issues)}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
