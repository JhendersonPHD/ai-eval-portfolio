"""Wave 1400: benchmark card alignment — pages were re-stamped to
5,552 by a parallel wave while the W1395 pin still said 5,545.
Pin the current live count (collect-only 2026-12-30: 5,552 in
tests/ + 5 in matcher-bench/tests) and the shared snippet/Expect
line across all 4 pages; no stale counts may linger."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html", "recruiter-pack.html")
SNIPPET = ('python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; pytest -q matcher-bench/tests'
           '&#10;python3 ../build/preflight_publish_audit.py --dry-run')


def test_pages_aligned_on_live_count_snippet_and_expect():
    for name in PAGES:
        h = (ROOT / "site" / name).read_text()
        assert "5,552 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30" in h, name
        assert "5,545 in tests/" not in h and "5,530 in tests/" not in h, name
        assert "498 passed (0 failed, 0 network calls)" in h, name
        assert "SUMMARY: 3 not-reproducible" in h, name
        assert SNIPPET in h, name
        # air-gap: no fleet internals in the public footnote zone
        assert "ZWork" not in h.split("audit90-note")[1].split("</p>")[0] if "audit90-note" in h else True
