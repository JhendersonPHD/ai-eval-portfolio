#!/usr/bin/env python3
"""W382: collect census must print its sum, and be a strict superset.

Distinct from W311 (pinned <= A+B, cross-page agreement): every collect
statement "(A in tests/ + B in matcher-bench/tests, measured DATE)"
must be followed by "= {A+B:,} total", and A+B must strictly exceed the
pinned subset (a bare collect equal to the pinned subset is not
"collects more"). Stdlib only.
"""
import argparse, re, sys
from pathlib import Path

PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]
COLLECT_RE = re.compile(
    r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured "
    r"(\d{4}-\d{2}-\d{2})\) = ([\d,]+) total")
PINNED_RE = re.compile(r"([\d,]+) is the pinned offline-check subset")


def _num(s):
    return int(s.replace(",", ""))


def check_page(text):
    issues = []
    collects = COLLECT_RE.findall(text)
    if not collects:
        return ["collect statement with printed total missing"]
    pin = PINNED_RE.search(text)
    if not pin:
        return ["pinned-subset statement missing"]
    pinned = _num(pin.group(1))
    for a, b, _date, total in collects:
        a, b, total = _num(a), _num(b), _num(total)
        if total != a + b:
            issues.append(f"printed total {total:,} != {a:,} + {b} = {a + b:,}")
        if total <= pinned:
            issues.append(f"collect total {total:,} not strictly above pinned {pinned}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    bad = False
    for rel in PAGES:
        path = root / rel
        if not path.is_file():
            print(f"{rel}: MISSING"); bad = True; continue
        issues = check_page(path.read_text(encoding="utf-8"))
        if issues:
            for issue in issues:
                print(f"{rel}: {issue}")
            bad = True
        else:
            print(f"{rel}: OK")
    print("COLLECT_TOTAL_OK" if not bad else "COLLECT_TOTAL_DRIFT")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
