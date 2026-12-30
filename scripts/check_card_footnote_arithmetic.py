#!/usr/bin/env python3
"""W311: recruiter benchmark-card footnote arithmetic.

Distinct from check_benchmark_card (identity/dates) and
check_recruiter_benchmark_card (standalone parity): the numbers must
ADD UP. Per page: the pinned subset N in "N is the pinned offline-check
subset" must equal the Expect "N passed", must not exceed the bare
collect census A in tests/ + B in matcher-bench/tests, and all five
card pages (4 audit-90s + standalone recruiter-benchmark-card.html)
must agree on (N, A, B, measured date). Stdlib only.
"""
import argparse, re, sys
from pathlib import Path

PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]
PINNED_RE = re.compile(r"([\d,]+) is the pinned offline-check subset verified (\d{4}-\d{2}-\d{2})")
COLLECT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")
EXPECT_RE = re.compile(r"([\d,]+) passed \(0 failed")


def _num(s):
    return int(s.replace(",", ""))


def parse_page(text):
    """Return (pinned, collect_a, collect_b, date) or raise ValueError."""
    pin = PINNED_RE.search(text)
    col = COLLECT_RE.search(text)
    exp = EXPECT_RE.search(text)
    if not pin:
        raise ValueError("pinned-subset statement missing")
    if not col:
        raise ValueError("collect census (A in tests/ + B in matcher-bench/tests) missing")
    if not exp:
        raise ValueError("Expect 'N passed (0 failed' line missing")
    return _num(pin.group(1)), _num(col.group(1)), _num(col.group(2)), pin.group(2)


def check_page(text):
    try:
        pinned, a, b, date = parse_page(text)
    except ValueError as exc:
        return [str(exc)], None
    issues = []
    exp = EXPECT_RE.search(text)
    if _num(exp.group(1)) != pinned:
        issues.append(f"Expect {_num(exp.group(1))} passed != pinned subset {pinned}")
    if pinned > a + b:
        issues.append(f"pinned subset {pinned} exceeds bare collect {a} + {b} = {a + b}")
    if a <= 0 or b <= 0:
        issues.append(f"collect census must be positive: {a} + {b}")
    if date != COLLECT_RE.search(text).group(3):
        issues.append("pinned verified date != collect measured date")
    return issues, (pinned, a, b, date)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    seen, bad = {}, False
    for rel in PAGES:
        path = root / rel
        if not path.is_file():
            print(f"{rel}: MISSING"); bad = True; continue
        issues, key = check_page(path.read_text(encoding="utf-8"))
        for issue in issues:
            print(f"{rel}: {issue}"); bad = True
        if key:
            if key in seen:
                print(f"{rel}: OK {key[0]} pinned, {key[1]}+{key[2]} collect, {key[3]}")
            else:
                seen[key] = rel
    if len(seen) > 1:
        print(f"DRIFT: pages disagree: {seen}"); bad = True
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
