"""W859: benchmark-card footnote numbers are live, not stale.

W1358 pinned the audit-90s command/Expect/footnote shape on all four
pages. This pins the footnote's collect counts against a live
`pytest --collect-only` and runs the third command for real, so a
stale "5,455" or a moved preflight script fails here, not at a recruiter.
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")


def _collect_count(target):
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", target],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-200:]
    m = re.search(r"(\d+) tests? collected", r.stdout)
    assert m, r.stdout[-200:]
    return int(m.group(1))


def test_footnote_collect_counts_match_live_collection():
    live = {"tests/": _collect_count("tests/"),
            "matcher-bench/tests": _collect_count("matcher-bench/tests")}
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        m = re.search(r'audit90-note">(.*?)</p>', html, re.S)
        assert m, name
        for target, count in live.items():
            assert f"{count:,} in {target}" in m.group(1), (name, target, count)


def test_third_command_runs_and_prints_expect_line():
    r = subprocess.run([sys.executable, "../build/preflight_publish_audit.py", "--dry-run"],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode in (0, 1), r.stderr[-200:]
    assert "PREFLIGHT AUDIT" in (r.stdout + r.stderr), (r.stdout[-200:], r.stderr[-200:])
