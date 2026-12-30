"""Wave 1418: benchmark-card alignment, live-derived variant.

Unlike the hardcoded W1400 pin, the footnote count on all four pages is
checked against a fresh `pytest --collect-only` of tests/ (the same
measurement the footnote claims), the 3-command snippet is pinned
byte-for-byte, and the Expect trio must appear on every page. No stale
counts (5,530 / 5,545 / 5,585) may linger after a re-stamp."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html", "recruiter-pack.html")
SNIPPET = ('python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; pytest -q matcher-bench/tests'
           '&#10;python3 ../build/preflight_publish_audit.py --dry-run')
FOOTNOTE_RE = re.compile(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests, measured 2026-12-30")
EXPECT = ("SUMMARY: 3 not-reproducible", "498 passed (0 failed, 0 network calls)",
          "PREFLIGHT AUDIT: findings listed (exit 1 = scrub needed)")


def _live_count():
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/"],
                         cwd=ROOT, capture_output=True, text=True, timeout=120).stdout
    m = re.search(r"^(\d+) tests? collected", out, re.M)
    assert m, "collect-only produced no count"
    return int(m.group(1))


def test_footnote_matches_live_collect_only():
    live = _live_count()
    for name in PAGES:
        h = (ROOT / "site" / name).read_text(encoding="utf-8")
        counts = {int(m.replace(",", "")) for m in FOOTNOTE_RE.findall(h)}
        assert counts == {live}, (name, counts, live)


def test_snippet_and_expect_trio_aligned():
    for name in PAGES:
        h = (ROOT / "site" / name).read_text(encoding="utf-8")
        assert SNIPPET in h, name
        assert SNIPPET.count("&#10;") == 2, name  # exactly 3 commands
        for exp in EXPECT:
            assert exp in h, (name, exp)
        for stale in ("5,530 in tests/", "5,545 in tests/", "5,585 in tests/"):
            assert stale not in h, (name, stale)
        assert "ZWork" not in h and "Probate" not in h, name
