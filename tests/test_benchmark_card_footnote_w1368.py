"""Wave 1368: all four benchmark-card footnotes carry one exact, current
string — 498 subset verified 2026-12-30 and live collect 5,379 + 5.
Prevents the 498 date drifting a day behind the collect count (w1364)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")
FOOTNOTE = ("498 is the pinned offline-check subset verified 2026-12-30; "
            "bare <code>pytest -q</code> collects more "
            "(5,379 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)")

def test_all_four_pages_share_exact_footnote():
    pat = re.compile(r"498 is the pinned offline-check subset verified 2026-12-30"
                     r"(?:;| &mdash;) bare <code>pytest -q</code> collects more "
                     r"\(5,379 in tests/ \+ 5 in matcher-bench/tests, measured 2026-12-30\)")
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        assert pat.search(html), name
        assert "verified 2026-12-29" not in html, name
        assert "5,362 in tests/" not in html, name
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        m = re.search(r'audit90-note">(.*?)</p>', html, re.S)
        assert m and "5,379 in tests/ + 5 in matcher-bench/tests" in m.group(1), name
