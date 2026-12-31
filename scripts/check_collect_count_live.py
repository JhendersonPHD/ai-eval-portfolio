#!/usr/bin/env python3
"""Live collect-count check (Wave 618). Stdlib only.

W607 pins the footnote's collect counts statically (dates must agree).
This re-derives them: `pytest --collect-only -q tests/` and
`matcher-bench/tests/` live, and requires every benchmark-card page's
footnote `(N in tests/ + M in matcher-bench/tests, measured DATE)`
to match both live counts. Distinct from W611 (SUMMARY) and W614
(PREFLIGHT prefix): those check command output, this checks the
footnote's census. CLI: python3 scripts/check_collect_count_live.py
(rc 0 = match; ~15s for two collects)
"""
import re, subprocess, sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
COLLECT = re.compile(r"\(([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})\)")
COUNT_LINE = re.compile(r"(\d+) tests? collected")

def live_count(root, target):
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", target],
                       cwd=root, capture_output=True, text=True, timeout=180)
    m = COUNT_LINE.search(r.stdout.splitlines()[-1] if r.stdout else "")
    if not m:
        raise RuntimeError(f"collect {target}: no count line (rc={r.returncode})")
    return int(m.group(1))

def audit(root):
    root = Path(root)
    live = {"tests/": live_count(root, "tests/"),
            "matcher-bench/tests/": live_count(root, "matcher-bench/tests/")}
    issues = []
    for name in PAGES:
        text = (root / "site" / name).read_text(encoding="utf-8")
        hits = COLLECT.findall(text)
        if not hits:
            issues.append(f"{name}: collect footnote missing"); continue
        for a, b, _date in hits:
            if int(a.replace(",", "")) != live["tests/"]:
                issues.append(f"{name}: footnote {a} in tests/ != live {live['tests/']}")
            if int(b) != live["matcher-bench/tests/"]:
                issues.append(f"{name}: footnote {b} in matcher-bench/tests/ != live {live['matcher-bench/tests/']}")
    return issues

def main(argv=None):
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(__file__).resolve().parent.parent
    try:
        issues = audit(root)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"DRIFT {e}"); return 1
    for i in issues: print("DRIFT", i)
    print(f"{len(issues)} issue(s)")
    return 1 if issues else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
