#!/usr/bin/env python3
"""W385: Expect segments must read in <pre> command order.

Distinct from W379 (3 distinct commands present) and W311 (counts add
up): the Expect lines — SUMMARY (run_all_benchmarks), N passed
(pytest -q), PREFLIGHT AUDIT (preflight_publish_audit) — must appear
in the same order as their commands in the page's <pre> blocks, so a
reader maps each Expect to the command that produces it. Stdlib only.
"""
import argparse, re, sys
from pathlib import Path

PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]
EXPECT_MARKERS = [("SUMMARY:", "run_all_benchmarks.py"),
                  ("passed (0 failed", "pytest -q"),
                  ("PREFLIGHT AUDIT:", "preflight_publish_audit.py")]
PRE_RE = re.compile(r"<pre[^>]*>(.*?)</pre>", re.S)


def check_page(text):
    issues = []
    expect_pos = []
    for marker, _cmd in EXPECT_MARKERS:
        pos = text.find(marker)
        if pos == -1:
            issues.append(f"Expect marker missing: {marker}")
        expect_pos.append(pos)
    if len(expect_pos) == 3 and all(p >= 0 for p in expect_pos) and not (
            expect_pos[0] < expect_pos[1] < expect_pos[2]):
        issues.append("Expect segments out of order: SUMMARY < passed < PREFLIGHT AUDIT required")
    pres = PRE_RE.findall(text)
    joined = "\n".join(pres)
    cmd_pos = []
    for _marker, cmd in EXPECT_MARKERS:
        pos = joined.find(cmd)
        if pos == -1:
            issues.append(f"command missing in <pre>: {cmd}")
        cmd_pos.append(pos)
    if len(cmd_pos) == 3 and all(p >= 0 for p in cmd_pos) and not (
            cmd_pos[0] < cmd_pos[1] < cmd_pos[2]):
        issues.append("commands out of order in <pre>: run_all_benchmarks < pytest -q < preflight_publish_audit required")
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
    print("EXPECT_ORDER_OK" if not bad else "EXPECT_ORDER_DRIFT")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
