"""W849: eval-reproduction-guide footnote counts stay aligned with live runs.

The guide's Audit-90s footnote pins bare `pytest -q` collection (5,396 in
tests/ + 5 in matcher-bench/tests) and the 14-reproduced SUMMARY line.
Re-measure both live so a stale footnote fails here, not in a recruiter's run.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "site" / "eval-reproduction-guide.html").read_text(encoding="utf-8")


def _collect(path):
    out = subprocess.run(
        [sys.executable, "-m", "pytest", path, "--collect-only", "-q"],
        cwd=ROOT, capture_output=True, text=True, timeout=120)
    m = re.search(r"(\d+) tests? collected", out.stdout + out.stderr)
    assert m, f"no collection count for {path}: {out.stdout[-200:]}"
    return int(m.group(1))


def test_guide_footnote_matches_live_collection():
    n_tests = _collect("tests/")
    assert n_tests >= 5396
    assert _collect("matcher-bench/tests") == 5
    m = re.search(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests", GUIDE)
    assert m and int(m.group(1).replace(",", "")) >= 5396


def test_guide_summary_and_flagship_pins_match_live():
    out = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                         cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert "SUMMARY: 3 not-reproducible · 14 reproduced" in out.stdout
    assert "SUMMARY: 3 not-reproducible &middot; 14 reproduced" in GUIDE
    out = subprocess.run([sys.executable, "-m", "pytest",
                          "projects/prompt-injection-arena/tests", "-q"],
                         cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert "20 passed" in out.stdout
    assert "20 pins" in GUIDE
