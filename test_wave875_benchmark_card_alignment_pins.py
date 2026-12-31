"""Wave 875 pins — recruiter benchmark card: commands + footnotes aligned.

Extends Wave 216 (scripts/check_benchmark_card.py) and Wave 199 pins:
the four audit-90s cards stay in lockstep, the pinned 498-check subset
is not confused with the full collect, and the live runner still
reproduces 14 harnesses. Stdlib + subprocess only.
"""
import re
import subprocess
import html
import sys
from pathlib import Path

ROOT = Path(__file__).parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]


def _run(*args, timeout=120):
    return subprocess.run([sys.executable, *args], cwd=ROOT,
                          capture_output=True, text=True, timeout=timeout)


def test_checker_ok_on_all_four_pages():
    r = _run("scripts/check_benchmark_card.py")
    assert r.returncode == 0, r.stdout + r.stderr
    for page in PAGES:
        assert f"OK  {page}" in r.stdout, page


def test_recruiter_card_pre_and_copy_cmd_identical():
    page = (ROOT / "site/recruiter-pack.html").read_text(encoding="utf-8")
    card = page.split('id="audit-90s"', 1)[1].split("<section", 1)[0]
    pres = [html.unescape(re.sub(r"</?code>", "", p)).strip() for p in re.findall(r"<pre[^>]*>(.*?)</pre>", card, re.S)]
    copies = [html.unescape(c).strip() for c in re.findall(r'data-copy-cmd="([^"]+)"', card)]
    assert pres and copies
    assert "\n".join(pres) in copies


def test_expect_lines_and_dated_footnote_present():
    page = (ROOT / "site/recruiter-pack.html").read_text(encoding="utf-8")
    assert "Expect: SUMMARY: 5 not-reproducible · 14 reproduced" in page
    assert "Expect: 498 passed (0 failed, 0 network calls)" in page
    assert re.search(r"\d{1,2},\d{3} in tests/ \+ 5 in matcher-bench/tests, measured 2026-12-\d\d", page)
    assert "pinned offline-check subset" in page


def test_live_runner_reproduces_14_harnesses():
    r = _run("run_all_benchmarks.py", "--summary", timeout=120)
    assert r.returncode == 0, r.stdout[-500:] + r.stderr[-500:]
    assert "SUMMARY: 5 not-reproducible · 14 reproduced" in r.stdout


def test_card_air_gap_strict():
    page = (ROOT / "site/recruiter-pack.html").read_text(encoding="utf-8")
    card = page.split('id="audit-90s"', 1)[1].split("<section", 1)[0]
    for leak in ("GlassThorn", "192.168.", "10.0.", "172.16."):
        assert leak not in card, leak
