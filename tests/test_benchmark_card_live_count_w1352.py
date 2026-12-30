"""Wave 1352: benchmark-card footnotes track live --collect-only counts.

W389: the collect definition is the BARE `pytest --collect-only -q <path>` —
what w821, ops/update_benchmark_counts.py, and a recruiter literally
running the card's `pytest -q` all use. The old `--ignore` of this very
file measured 5,297 while the shipped cards and w821 demanded 5,298, so
no footnote could ever satisfy both live-count tests: the whack-a-mole
behind commit 571c352 (message says 5,297, content says 5,298).
"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")

def _collect(path):
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", str(path)],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    m = re.search(r"(\d+) tests collected", r.stdout)
    assert m, (path, r.stdout[-200:], r.stderr[-200:])
    return int(m.group(1))

def test_footnotes_match_live_collect_counts():
    tests_n = _collect(ROOT / "tests")
    matcher_n = _collect(ROOT / "matcher-bench" / "tests")
    for name in PAGES:
        html = (ROOT / "site" / name).read_text(encoding="utf-8")
        m = re.search(r'audit90-note">(.*?)</p>', html, re.S)
        assert m, name
        # W389: the measured DATE is derived from the card, not pinned as a
        # sibling literal (12-29 here vs wave220's literal 12-30 made the
        # cards permanently un-satisfiable); freshness is pinned by
        # test_benchmark_card_count_definition_w389.py.
        m2 = re.search(r"\((\d[\d,]*) in tests/ \+ (\d+) in matcher-bench/tests, "
                       r"measured (\d{4}-\d{2}-\d{2})\)", m.group(1))
        assert m2, (name, m.group(1)[:120])
        assert (int(m2.group(1).replace(",", "")), int(m2.group(2))) == (tests_n, matcher_n), name
        # W389: same class of literal-date pin; ops/update_benchmark_counts.py
        # only rewrites the numbers, so this would go red on the next
        # re-measure. Pattern pin; freshness owned by w389.
        assert re.search(r"498 is the pinned offline-check subset verified "
                         r"2026-\d\d-\d\d", m.group(1)), name
