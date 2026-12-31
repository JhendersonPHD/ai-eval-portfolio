"""W821: benchmark-card footnote collect count must equal the live count.

The W216 checker only proves the four cards agree with each other; a
shared stale number passed it for days (5,212 while live was 5,215).
This test re-collects and fails until the footnote is bumped.
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]

def _live_count():
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/"],
                         cwd=ROOT, capture_output=True, text=True, timeout=180).stdout
    m = re.search(r"(\d+) tests collected", out)
    assert m, out[-500:]
    return f"{int(m.group(1)):,}"


def test_footnote_counts_match_live_collect():
    live = _live_count()
    for page in PAGES:
        card = (ROOT / page).read_text(encoding="utf-8")
        m = re.search(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests, measured 2026-12-\d\d", card)
        assert m, f"{page}: footnote pattern missing"
        assert m.group(1) == live, f"{page}: footnote {m.group(1)} != live collect {live}"
