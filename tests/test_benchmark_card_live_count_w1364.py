"""Wave 1364: benchmark-card footnotes pin the live collect-only counts.

W393 rewrite: the original shipped hardcoded literals ("(5,362 ...)" and
"5362 tests collected"), so the test went stale the moment any sibling wave
added a test file — the same self-inflicted whack-a-mole recorded in
test_benchmark_card_live_count_w352/w389 (5,325 -> 5,362 -> 5,365 in one day).
w1352 already compares against a live collect; this pins the full footnote
STRING identity across the four cards plus the live number, with no literal
count, so it can never rot.
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")
NOTE_RE = re.compile(r"\((\d[\d,]*) in tests/ \+ (\d+) in matcher-bench/tests, "
                     r"measured (\d{4}-\d{2}-\d{2})\)")

def _collect(target):
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", target],
                       capture_output=True, text=True, cwd=ROOT, timeout=180)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    assert m, (target, r.stdout[-200:], r.stderr[-200:])
    return int(m.group(1))

def test_all_four_pages_pin_identical_footnotes():
    notes = {}
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        m = NOTE_RE.search(html)
        assert m, name
        notes[name] = m.group(0)
    assert len(set(notes.values())) == 1, notes

def test_live_collect_matches_footnote():
    tests_n, matcher_n = _collect("tests"), _collect("matcher-bench/tests")
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        m = NOTE_RE.search(html)
        assert m, name
        assert (int(m.group(1).replace(",", "")), int(m.group(2))) == (tests_n, matcher_n), (
            name, m.group(0), f"live {tests_n:,}+{matcher_n}")

def test_stale_literal_counts_are_gone():
    # Historical stamps must not resurface in any card.
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        for dead in ("5,343 in tests/", "5,313 in tests/", "5,298 in tests/", "5,240 in tests/"):
            assert dead not in html, (name, dead)
