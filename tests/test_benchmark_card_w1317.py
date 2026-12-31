import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = {n: (SITE / n).read_text(encoding="utf-8")
         for n in ("index.html", "proof-matrix.html", "recruiter-pack.html")}

COMMANDS = [
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
]
EXPECT = [
    "3 not-reproducible", "14 reproduced", "498 passed",
    "PREFLIGHT AUDIT: findings listed", "exit 1 = scrub needed",
]


def test_three_commands_in_order_on_all_pages():
    for name, html in PAGES.items():
        html = html.replace("&amp;", "&")
        pos = [html.find(c) for c in COMMANDS]
        assert all(p >= 0 for p in pos), (name, pos)
        assert pos == sorted(pos), (name, pos)


def test_expect_footnote_fragments_on_all_pages():
    for name, html in PAGES.items():
        assert "Expect:" in html, name
        for frag in EXPECT:
            assert frag in html, (name, frag)


def test_recruiter_pack_as_of_footnote():
    html = PAGES["recruiter-pack.html"]
    assert re.search(r"counts above \(36 case studies, 14/14 harnesses, 498 offline checks\) are as of 2026-12-\d\d", html)
    assert "re-run the 3 commands to re-verify" in html


def test_headline_numbers_and_air_gap():
    for name, html in PAGES.items():
        assert "36" in html and "14/14" in html and "498" in html, name
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name


def test_live_summary_run_matches_footnote():
    r = subprocess.run([sys.executable, str(ROOT / "run_all_benchmarks.py"), "--summary"],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    assert "SUMMARY: 3 not-reproducible" in r.stdout
    assert "14 reproduced" in r.stdout
