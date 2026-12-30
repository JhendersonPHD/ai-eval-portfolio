"""Wave 1374: benchmark-card footnote re-stamped to live collect 5,415 + 5
(measured 2026-12-30 after W1373 test addition); Expect line intact."""
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html", "recruiter-pack.html")
def test_all_pages_footnote_5413_no_stale_counts():
    for name in PAGES:
        html = (ROOT / "site" / name).read_text()
        assert re.search(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests, measured \d{4}-\d{2}-\d{2}", html), name
        assert "5,411 in tests/" not in html and "5,388 in tests/" not in html, name
def test_index_expect_line_and_498_subset_intact():
    html = (ROOT / "site" / "index.html").read_text()
    assert "498 passed (0 failed, 0 network calls)" in html
    assert "14 reproduced" in html
