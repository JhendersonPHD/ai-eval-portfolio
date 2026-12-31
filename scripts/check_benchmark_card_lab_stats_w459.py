#!/usr/bin/env python3
"""Close the recruiter-card triangle on its third corner (Wave 459).

W1010 ties the card JSON footnote to a LIVE pytest collect, and
build_recruiter_benchmark_card_json.py --check ties the JSON to the card
HTML. Nothing tied the Benchmark Card Lab hero stats
(site/benchmark-card-lab.html "tests collected (A + B matcher-bench)") to
either corner, so when the footnote was re-stamped 6,901 -> 7,087 -> 7,100
the lab quietly kept "7,092 (7,087 + 5)" and its test asserted the stale
number verbatim. A recruiter comparing the lab hero to the card footnote
sees two different totals for the same suite.

Law: the lab stat line must agree with site/recruiter-benchmark-card.json
(total, tests/ part, matcher-bench part, measured date) — the JSON is the
single stamped source; a stamp pass edits card HTML -> rebuilds JSON, and
this gate then names the lab as the remaining drift. Stdlib only.
Exit 0 = consistent, 1 = drift (or missing line).
"""
import argparse, json, re, sys
from pathlib import Path

LAB = "site/benchmark-card-lab.html"
JSON = "site/recruiter-benchmark-card.json"
# <li><strong>7,105</strong><span>tests collected (7,100 + 5 matcher-bench,
# measured 2026-12-31)</span></li>
STAT_RE = re.compile(
    r"<li><strong>([\d,]+)</strong><span>tests collected \("
    r"([\d,]+) \+ (\d+) matcher-bench, measured (\d{4}-\d{2}-\d{2})\)"
    r"</span></li>")


def check(root: Path):
    """Return (issues, census). issues empty = consistent."""
    lab = (root / LAB).read_text(encoding="utf-8")
    card = json.loads((root / JSON).read_text(encoding="utf-8"))
    fn = card["footnote"]
    m = STAT_RE.search(lab)
    if not m:
        return [f"{LAB}: hero stat line missing or not in stamped form "
                f"(total + tests + matcher-bench + measured date)"], {}
    total, tests, mb, date = (g.replace(",", "") for g in m.groups())
    issues = []
    want = (str(fn["total_collected"]), str(fn["tests_collected"]),
            str(fn["matcher_bench_collected"]), fn["measured_date"])
    got = (total, tests, mb, date)
    for field, g, w in zip(("total", "tests", "matcher-bench", "measured"),
                           got, want):
        if g != w:
            issues.append(f"lab {field} {g} != card JSON {w}")
    census = {"lab_total": int(total), "lab_tests": int(tests),
              "lab_matcher_bench": int(mb), "lab_measured": date,
              "json_total": fn["total_collected"]}
    return issues, census


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    root = Path(a.root)
    issues, census = check(root)
    for i in issues:
        print("DRIFT", i)
    print(f"{len(issues)} drift(s); census {census}")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
