#!/usr/bin/env python3
"""Wave 977: benchmark-card footnote arithmetic + Expect alignment.

Distinct from W327 (field-by-field JSON/HTML parity) and W966 (paths):
  - HTML footnote states "X in tests/ + Y in matcher-bench/tests = Z
    total" — verify X + Y == Z (arithmetic, not just presence).
  - JSON footnote.tests_collected / matcher_bench_collected must equal
    the HTML footnote numbers; pinned_subset.passed must appear in HTML.
  - every JSON expect line appears verbatim in the HTML.
Stdlib only. Exit 0 aligned, 1 drift.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "site" / "recruiter-benchmark-card.html"
JSON_PATH = ROOT / "site" / "recruiter-benchmark-card.json"
FOOT_RE = re.compile(
    r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured "
    r"(\d{4}-\d{2}-\d{2})\) = ([\d,]+) total")


def check(html_text, data):
    issues = []
    m = FOOT_RE.search(html_text)
    if not m:
        return ["HTML footnote census pattern not found"]
    tests_n, matcher_n, measured, total = m.groups()
    if int(tests_n.replace(",", "")) + int(matcher_n) != int(total.replace(",", "")):
        issues.append(f"footnote arithmetic: {tests_n} + {matcher_n} != {total}")
    foot = data.get("footnote", {})
    if foot.get("tests_collected") != int(tests_n.replace(",", "")):
        issues.append(f"JSON tests_collected {foot.get('tests_collected')} != HTML {tests_n}")
    if foot.get("matcher_bench_collected") != int(matcher_n):
        issues.append(f"JSON matcher_bench_collected {foot.get('matcher_bench_collected')} != HTML {matcher_n}")
    if foot.get("measured_date") != measured:
        issues.append(f"JSON measured_date {foot.get('measured_date')} != HTML {measured}")
    passed = data.get("pinned_subset", {}).get("passed")
    if passed is not None and str(passed) not in html_text:
        issues.append(f"pinned passed {passed} not in HTML")
    for line in data.get("expect", []):
        if html.unescape(line) not in html.unescape(html_text):
            issues.append(f"expect line not verbatim in HTML: {line}")
    return issues


def main():
    issues = check(PAGE.read_text(encoding="utf-8"),
                   json.loads(JSON_PATH.read_text(encoding="utf-8")))
    for i in issues:
        print(f"  {i}")
    print(f"footnote-arithmetic: {'OK' if not issues else f'{len(issues)} issue(s)'}")
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
