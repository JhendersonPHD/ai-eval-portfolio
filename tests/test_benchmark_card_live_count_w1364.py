"""Wave 1364: benchmark-card footnotes pin the live collect-only counts
measured 2026-12-30 (5,362 in tests/ + 5 in matcher-bench/tests), not a
stale re-stamp. w1358 pins shape only; this pins the numbers."""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")

def test_all_four_pages_pin_live_counts():
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        assert "(5,362 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)" in html, name
        assert "5,343 in tests/" not in html, name

def test_live_collect_matches_footnote():
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-200:]
    assert "5362 tests collected" in r.stdout, r.stdout[-200:]
    r2 = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q",
                         "matcher-bench/tests"], capture_output=True, text=True,
                        cwd=ROOT, timeout=60)
    assert "5 tests collected" in r2.stdout, r2.stdout[-200:]
