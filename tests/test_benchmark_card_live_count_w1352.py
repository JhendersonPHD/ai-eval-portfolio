"""Wave 1352: benchmark-card footnotes track live --collect-only counts."""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")

def _collect(path):
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", str(path),
                        "--ignore", str(ROOT / "tests" / "test_benchmark_card_live_count_w1352.py")],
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
        assert f"({tests_n:,} in tests/ + {matcher_n} in matcher-bench/tests, measured 2026-12-29)" in m.group(1), name
        assert "498 is the pinned offline-check subset verified 2026-12-29" in m.group(1), name
