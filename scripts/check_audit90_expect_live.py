#!/usr/bin/env python3
"""Audit-90 Expect check (Wave 614). Stdlib only.

Live-runs `../build/preflight_publish_audit.py --dry-run` from the
portfolio root and checks the PREFLIGHT AUDIT prefix on all 5
benchmark-card pages (counts are dynamic, so only the prefix is
live-checked). Also pins `498 passed (0 failed, 0 network calls)`
presence on all 5 pages — a dated pinned subset (verified
2026-12-30), not re-derived here. SUMMARY is covered by
check_benchmark_expect_live.py (W611).
CLI: python3 scripts/check_audit90_expect_live.py (rc 0 = match)
"""
import subprocess, sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
      "recruiter-pack.html", "eval-reproduction-guide.html"]
PREFIX = "PREFLIGHT AUDIT:"
PINNED = "498 passed (0 failed, 0 network calls)"

def audit(root):
    r = subprocess.run([sys.executable, "../build/preflight_publish_audit.py", "--dry-run"],
                       cwd=root, capture_output=True, text=True, timeout=120)
    issues = []
    if r.returncode not in (0, 1): issues.append(f"preflight rc={r.returncode} (Expect: exit 1 = scrub needed)")
    if PREFIX not in r.stdout.splitlines()[0] if r.stdout else True:
        issues.append("first line lacks PREFLIGHT AUDIT: prefix")
    for name in PAGES:
        text = (Path(root) / "site" / name).read_text(encoding="utf-8")
        if PREFIX not in text: issues.append(f"{name}: missing {PREFIX} Expect")
        if PINNED not in text: issues.append(f"{name}: missing pinned {PINNED!r}")
    return issues

def main(argv=None):
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(__file__).resolve().parent.parent
    issues = audit(root)
    for i in issues: print("DRIFT", i)
    print(f"{len(issues)} issue(s)")
    return 1 if issues else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
