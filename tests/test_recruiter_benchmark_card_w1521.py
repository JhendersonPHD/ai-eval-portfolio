"""Wave 1521: benchmark card collect-count re-stamp #2.

Live collect measured 2026-12-31: 6,883 tests in tests/ + 5 in
matcher-bench/tests (re-stamped at W1551; was 6,819 at W1521).
All five audit-90s pages + the JSON twin must carry 6,883, and the
Expect line must match the live run_all_benchmarks.py --summary output.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]
FOOTNOTE = "6,883 in tests/ + 5 in matcher-bench/tests, measured 2026-12-31"


def test_all_five_pages_carry_6883_footnote():
    for page in PAGES:
        text = (ROOT / page).read_text()
        assert FOOTNOTE in text, page
        assert "6,868 in tests/" not in text, page
        assert "6,834 in tests/" not in text, page
        assert "6,819 in tests/" not in text, page
        assert "6,320 in tests/" not in text, page


def test_json_twin_matches_6883():
    d = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    assert d["footnote"]["tests_collected"] == 6883
    assert d["footnote"]["matcher_bench_collected"] == 5
    assert d["footnote"]["measured_date"] == "2026-12-31"
    assert d["pinned_subset"] == {"passed": 498, "verified_date": "2026-12-31"}


def test_checkers_and_json_builder_pass():
    for script in ("scripts/build_recruiter_benchmark_card_json.py",
                   "scripts/check_recruiter_benchmark_card.py",
                   "scripts/check_benchmark_card.py"):
        r = subprocess.run([sys.executable, script, "--check"] if "build_" in script
                           else [sys.executable, script],
                           cwd=ROOT, capture_output=True, text=True)
        assert r.returncode == 0, (script, r.stdout, r.stderr)


def test_live_summary_line_matches_expect():
    r = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                       cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert r.returncode == 0, r.stderr
    assert "SUMMARY: 5 not-reproducible · 14 reproduced" in r.stdout
