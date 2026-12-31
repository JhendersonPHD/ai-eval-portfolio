"""Wave 330 — recruiter benchmark card counts pinned to a real measurement.

2026-12-30 (re-measured Wave 344): `pytest tests/ --collect-only` = 6081,
`pytest matcher-bench/tests --collect-only` = 5. The HTML card (source of
truth) was re-stamped; the JSON was regenerated from it. Pin both so
a future count edit without a re-measure fails here, not silently.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "site/recruiter-benchmark-card.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text(encoding="utf-8"))


def test_json_footnote_pinned_to_measured_counts():
    assert DATA["footnote"]["tests_collected"] == 6081
    assert DATA["footnote"]["matcher_bench_collected"] == 5
    assert DATA["footnote"]["measured_date"] == "2026-12-30"


def test_html_mentions_pinned_counts_and_date():
    assert "6,081 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30" in HTML


def test_builder_check_clean():
    r = subprocess.run(
        [sys.executable, "scripts/build_recruiter_benchmark_card_json.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
