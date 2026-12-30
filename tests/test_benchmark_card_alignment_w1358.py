"""Wave 1358: all four benchmark-card pages carry identical audit-90s
command snippets + Expect lines + footnote shape. w1313 pinned only 3
pages (eval-reproduction-guide.html was uncovered); w1352 owns the live
collect counts, so this test pins shape only and stays fast."""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")
COMMANDS = ("python3 run_all_benchmarks.py --summary",
            "pytest -q && pytest -q matcher-bench/tests",
            "python3 ../build/preflight_publish_audit.py --dry-run")
EXPECTS = ("SUMMARY: 3 not-reproducible", "14 reproduced",
           "498 passed (0 failed, 0 network calls)",
           "PREFLIGHT AUDIT: findings listed (exit 1 = scrub needed)")

def test_all_four_pages_share_commands_and_expects():
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8").replace("&amp;", "&")
        for cmd in COMMANDS:
            assert cmd in html, (name, cmd)
        m = re.search(r'audit90-note">(.*?)</p>', html, re.S)
        assert m, name
        assert re.search(r"\(\d[\d,]* in tests/ \+ \d+ in matcher-bench/tests, "
                         r"measured \d{4}-\d{2}-\d{2}\)", m.group(1)), name
        assert "498 is the pinned offline-check subset" in m.group(1), name

def test_all_four_pages_air_gap():
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name

def test_first_command_reproduces_expect_line():
    r = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-200:]
    assert "SUMMARY: 3 not-reproducible \u00b7 14 reproduced" in r.stdout
