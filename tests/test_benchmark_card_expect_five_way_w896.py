"""W896: the Expect lines (SUMMARY / 498 passed / PREFLIGHT) are identical
on all five benchmark-card pages, including the standalone card W872 missed,
and the SUMMARY line matches a live run_all_benchmarks.py --summary."""
import html, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]
EXPECT_RES = [
    re.compile(r"SUMMARY: \d+ not-reproducible · \d+ reproduced"),
    re.compile(r"\d+ passed \(0 failed, 0 network calls\)"),
    re.compile(r"PREFLIGHT AUDIT: findings listed \(exit 1 = scrub needed\)"),
]


def _expects(page):
    text = html.unescape((ROOT / page).read_text(encoding="utf-8"))
    found = []
    for rx in EXPECT_RES:
        m = rx.search(text)
        assert m, f"{page}: no Expect matching {rx.pattern}"
        found.append(m.group(0))
    return tuple(found)


def test_all_five_pages_share_identical_expect_lines():
    sets = {page: _expects(page) for page in PAGES}
    assert len(set(sets.values())) == 1, sets


def test_live_summary_matches_all_five_expect_lines():
    out = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                         cwd=ROOT, capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-200:]
    m = EXPECT_RES[0].search(out.stdout)
    assert m, out.stdout[-300:]
    for page in PAGES:
        assert _expects(page)[0] == m.group(0), page
