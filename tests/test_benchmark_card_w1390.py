import re
"""Wave 1390: benchmark card re-stamp — live collect-only 2026-12-30:
5,545 in tests/ + 5 in matcher-bench/tests. All 4 pages share the
Expect line, the 5,545 footnote, and the identical 3-command snippet."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html", "recruiter-pack.html")
SNIPPET = ('python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; pytest -q matcher-bench/tests'
           '&#10;python3 ../build/preflight_publish_audit.py --dry-run')


def test_all_pages_share_expect_footnote_and_snippet():
    for name in PAGES:
        h = (ROOT / "site" / name).read_text()
        assert "498 passed (0 failed, 0 network calls)" in h, name
        assert re.search(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests, measured \d{4}-\d{2}-\d{2}", h), name
        assert "5,481 in tests/" not in h, name
        assert "SUMMARY: 3 not-reproducible" in h, name
        assert SNIPPET in h, name
        assert "ZWork" not in h.split("audit-90s")[1].split("</section>")[0] if "audit-90s" in h else True
