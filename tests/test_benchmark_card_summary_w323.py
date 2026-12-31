"""Wave 323: SUMMARY Expect line stays live (distinct from W320 collect pin).

Runs run_all_benchmarks.py --summary once and asserts every audit-90s
card's Expect line matches the live SUMMARY, not a stale copy.
"""
import html, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]

def test_live_summary_matches_all_expect_lines():
    r = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                       capture_output=True, text=True, cwd=ROOT, timeout=240)
    assert r.returncode == 0, r.stdout[-300:] + r.stderr[-300:]
    m = re.search(r"SUMMARY: (\d+) not-reproducible (?:&middot;|·) (\d+) reproduced", r.stdout)
    assert m, r.stdout[-300:]
    live = f"SUMMARY: {m.group(1)} not-reproducible · {m.group(2)} reproduced"
    for page in PAGES:
        text = html.unescape((ROOT / page).read_text())
        assert live in text, f"{page}: Expect line != live {live!r}"

def test_expect_lines_agree_across_pages():
    found = set()
    for page in PAGES:
        m = re.search(r"SUMMARY: \d+ not-reproducible · \d+ reproduced",
                      html.unescape((ROOT / page).read_text()))
        assert m, f"{page}: no SUMMARY Expect line"
        found.add(m.group(0).replace("&middot;", "·"))
    assert len(found) == 1, found
