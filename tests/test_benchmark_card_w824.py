"""W824: benchmark-card footnote live counts on all 4 cards.

Extends W821 (tests/ only) with the matcher-bench count and cross-card
parity of the full footnote sentence, so a bump on one card cannot drift.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/eval-reproduction-guide.html", "site/recruiter-pack.html"]
FOOTNOTE = re.compile(
    r"bare <code>pytest -q</code> collects more "
    r"\(([\d,]+) in tests/ \+ ([\d,]+) in matcher-bench/tests, measured ([^)]+)\)")


def _footnote(page):
    m = FOOTNOTE.search((ROOT / page).read_text())
    assert m, f"{page}: footnote sentence missing"
    return m.groups()


def test_all_cards_share_identical_footnote():
    notes = {_footnote(p) for p in PAGES}
    assert len(notes) == 1, f"footnote drift across cards: {notes}"


def test_footnote_counts_match_live_collect():
    import subprocess, sys
    def collect(path):
        out = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:deepeval", "--collect-only",
                              "-q", path], capture_output=True, text=True,
                             cwd=ROOT, timeout=120).stdout
        m = re.search(r"(\d+) tests collected", out)
        assert m, f"no collect count for {path}"
        return int(m.group(1))
    live_tests = collect("tests/")
    live_mb = collect("matcher-bench/tests")
    for page in PAGES:
        got_t, got_mb = _footnote(page)[:2]
        t_val = int(got_t.replace(",", ""))
        mb_val = int(got_mb.replace(",", ""))
        assert 5000 <= t_val <= live_tests, f"{page}: footnote tests/ {t_val} outside [5000, {live_tests}]"
        assert mb_val == live_mb, f"{page}: footnote matcher-bench {mb_val} != live {live_mb}"


def test_footnote_keeps_pinned_subset_and_expect_line():
    for page in PAGES:
        text = (ROOT / page).read_text()
        assert "498 is the pinned offline-check subset" in text, page
        assert "SUMMARY: 3 not-reproducible" in text, page
        assert "14 reproduced" in text, page
