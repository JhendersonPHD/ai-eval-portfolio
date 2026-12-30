"""Wave 1463: standalone recruiter-benchmark-card Copy-All alignment.

The four audit-90s pages carry a Copy-All button whose data-copy-cmd
joins the pinned 3 commands; the standalone card only showed the
<pre>. Now it carries the same button, and the committed JSON
(commands / expect / footnote) is pinned to the HTML so a snippet
edit cannot drift from the machine-readable record.
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
DATA = json.loads((REPO / "site" / "recruiter-benchmark-card.json").read_text(encoding="utf-8"))
EXPECTED = [
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
]


def test_copy_all_button_joins_pinned_commands():
    m = re.search(r'id="recruiter-card-copy-all"[^>]*data-copy-cmd="([^"]+)"', HTML)
    assert m, "Copy-All button missing"
    assert html.unescape(m.group(1)).splitlines() == EXPECTED
    assert 'data-copy-label="all 3 verification commands"' in HTML
    assert 'id="recruiter-card-status"' in HTML


def test_copy_all_matches_visible_pre_and_json():
    pre = re.search(r"<pre><code>(.*?)</code></pre>", HTML, re.S).group(1)
    assert html.unescape(pre).strip().splitlines() == EXPECTED
    assert DATA["commands"] == EXPECTED


def test_expect_triplet_and_footnote_match_json():
    for expect in DATA["expect"]:
        assert expect in HTML, expect
    assert DATA["pinned_subset"]["passed"] == 498
    assert f"{DATA['footnote']['tests_collected']:,} in tests/ + {DATA['footnote']['matcher_bench_collected']} in matcher-bench/tests, measured {DATA['footnote']['measured_date']}" in HTML
    assert DATA["pinned_subset"]["verified_date"] == DATA["footnote"]["measured_date"]


def test_checker_and_json_generator_still_pass():
    for argv in (["scripts/check_benchmark_card.py"],
                 ["scripts/build_recruiter_benchmark_card_json.py", "--check"]):
        r = subprocess.run([sys.executable, *argv], cwd=REPO,
                           capture_output=True, text=True)
        assert r.returncode == 0, argv + [r.stdout, r.stderr]
