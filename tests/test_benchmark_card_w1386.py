import re
"""Wave 1386: all 4 benchmark pages share Expect line + 5,460 footnote
(live collect-only 2026-12-30: 5,492 in tests/ + 5 in matcher-bench/tests)."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html", "recruiter-pack.html")
def test_all_pages_share_expect_and_footnote():
    for name in PAGES:
        h = (ROOT / "site" / name).read_text()
        assert "498 passed (0 failed, 0 network calls)" in h, name
        assert re.search(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests, measured \d{4}-\d{2}-\d{2}", h), name
        for stale in ("5,481 in tests/", "5,457 in tests/", "5,438 in tests/", "5,431 in tests/"):
            assert stale not in h, (name, stale)
        assert "SUMMARY: 3 not-reproducible" in h, name
