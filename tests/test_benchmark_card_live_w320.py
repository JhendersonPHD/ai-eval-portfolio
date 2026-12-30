"""Wave 320: benchmark-card footnote stays live-fresh (distinct from mm4 base).

The 5,862 -> 5,876 drift (2026-12-30) passed every static alignment gate
while the footnote was stale. This pins the footnote against a real
pytest --collect-only run and the JSON mirror against the HTML card.
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]
COUNT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")

def _collect(target):
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", target],
                       capture_output=True, text=True, cwd=ROOT)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    assert m, r.stdout[-200:]
    return int(m.group(1))

def test_all_five_pages_match_live_collect():
    live = (_collect("tests/"), _collect("matcher-bench/tests"))
    for page in PAGES:
        m = COUNT_RE.search((ROOT / page).read_text())
        assert m, f"{page}: no dated collect-count footnote"
        assert (int(m.group(1).replace(",", "")), int(m.group(2))) == live, \
            f"{page}: footnote {m.groups()} != live {live}"

def test_json_mirror_matches_html_card():
    html = (ROOT / "site/recruiter-benchmark-card.html").read_text()
    data = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    mh = COUNT_RE.search(html)
    assert mh, "HTML card: no dated collect-count footnote"
    fn = data["footnote"]
    assert fn["tests_collected"] == int(mh.group(1).replace(",", ""))
    assert fn["matcher_bench_collected"] == int(mh.group(2))
    assert fn["measured_date"] == mh.group(3)
