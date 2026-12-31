#!/usr/bin/env python3
"""Live Expect check (Wave 611). Stdlib only.

Runs `python3 run_all_benchmarks.py --summary` live and compares its
SUMMARY line against the Expect line on all 5 benchmark-card pages.
The pinned `498 passed` / collect-census counts are dated footnotes
(verified 2026-12-30), not live-recomputed here — the census grows as
tests are added, so only SUMMARY is re-derived every run.
CLI: python3 scripts/check_benchmark_expect_live.py (rc 0 = live match)
"""
import html, re, subprocess, sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
      "recruiter-pack.html", "eval-reproduction-guide.html"]
SUMMARY_RE = re.compile(r"SUMMARY: [^<\n]+")

def live_summary(root):
    r = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                       cwd=root, capture_output=True, text=True, timeout=120)
    m = SUMMARY_RE.search(r.stdout)
    return (m.group(0).strip() if m else None), r.returncode

def audit(root):
    live, rc = live_summary(root)
    if rc != 0: return [f"run_all_benchmarks --summary rc={rc}"]
    if not live: return ["no SUMMARY line in live output"]
    issues = []
    for name in PAGES:
        text = (Path(root) / "site" / name).read_text(encoding="utf-8")
        found = {html.unescape(m.group(0)).strip() for m in SUMMARY_RE.finditer(text)}
        if live not in found: issues.append(f"{name}: Expect SUMMARY {sorted(found) or 'missing'} != live {live!r}")
    return issues

def main(argv=None):
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(__file__).resolve().parent.parent
    issues = audit(root)
    for i in issues: print("DRIFT", i)
    print(f"{len(issues)} issue(s)")
    return 1 if issues else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
