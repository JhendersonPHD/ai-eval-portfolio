"""Wave 1518: recruiter benchmark card collect-count re-stamp.

Live collect measured 2026-12-31: 6,452 tests in tests/ + 5 in
matcher-bench/tests (was 6,320). All five audit-90s pages must carry the
same footnote, the JSON twin must match, and the card stays L2/L3 air-gapped.
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]
FOOTNOTE = "6,452 in tests/ + 5 in matcher-bench/tests, measured 2026-12-31"
COMMANDS = ["python3 run_all_benchmarks.py --summary",
            "pytest -q && pytest -q matcher-bench/tests",
            "python3 ../build/preflight_publish_audit.py --dry-run"]


def test_all_five_pages_carry_restamped_footnote():
    for page in PAGES:
        text = (ROOT / page).read_text()
        assert FOOTNOTE in text, page
        assert "6,320 in tests/" not in text, page


def test_json_twin_matches_html():
    d = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    assert d["footnote"]["tests_collected"] == 6452
    assert d["footnote"]["matcher_bench_collected"] == 5
    assert d["footnote"]["measured_date"] == "2026-12-31"
    assert d["commands"] == COMMANDS
    assert d["pinned_subset"] == {"passed": 498, "verified_date": "2026-12-31"}


def test_json_builder_check_and_card_checker_pass():
    for script in ("scripts/build_recruiter_benchmark_card_json.py",
                   "scripts/check_recruiter_benchmark_card.py",
                   "scripts/check_benchmark_card.py"):
        r = subprocess.run([sys.executable, script, "--check"] if "build_" in script
                           else [sys.executable, script],
                           cwd=ROOT, capture_output=True, text=True)
        assert r.returncode == 0, (script, r.stdout, r.stderr)


def test_card_air_gap_and_single_h1():
    text = (ROOT / "site/recruiter-benchmark-card.html").read_text()
    assert len(re.findall(r"<h1[\s>]", text, re.I)) == 1
    for leak in ("GlassThorn", "192.168.", "10.0.", "172.16."):
        assert leak not in text, leak
