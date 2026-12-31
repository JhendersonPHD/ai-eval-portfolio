#!/usr/bin/env python3
"""ft7 Wave 393 — footnote collect arithmetic.

Distinct from W607 (Expect count == Footnote pinned count, dates agree)
and W390 (snippet flags vs --help): the footnote's collect line
`(X in tests/ + Y in matcher-bench/tests, measured DATE) = Z total`
must actually add up (X + Y == Z), and the pinned subset must not
exceed the bare collect total. A hand-edited count that breaks the sum
fails here. Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
COLLECT = re.compile(
    r"\(([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})\)"
    r"\s*=\s*([\d,]+) total")
PINNED = re.compile(r"Footnote: ([\d,]+) is the pinned offline-check subset verified (\d{4}-\d{2}-\d{2})")


def _num(s: str) -> int:
    return int(s.replace(",", ""))


def check_page(text: str) -> list[str]:
    issues = []
    coll = COLLECT.search(text)
    pin = PINNED.search(text)
    if not coll:
        issues.append("collect line missing")
    if not pin:
        issues.append("pinned footnote missing")
    if coll:
        x, y, _date, z = _num(coll.group(1)), _num(coll.group(2)), coll.group(3), _num(coll.group(4))
        if x + y != z:
            issues.append(f"collect arithmetic: {x} + {y} != {z}")
        if pin and _num(pin.group(1)) > z:
            issues.append(f"pinned {_num(pin.group(1))} exceeds collect total {z}")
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
