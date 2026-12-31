"""W1010: benchmark-card live truth — scoped collect + SUMMARY line vs JSON."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_json_footnote_is_6883_plus_5():
    data = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    assert data["footnote"] == {"matcher_bench_collected": 5, "measured_date": "2026-12-31",
                                "tests_collected": 6883, "total_collected": 6888}
    assert data["expect"][0] == "SUMMARY: 5 not-reproducible · 14 reproduced"


def test_live_collect_and_summary_match_json():
    rc = subprocess.run([sys.executable, "scripts/check_benchmark_card_live_w1010.py"],
                        cwd=ROOT, capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout
    assert "OK benchmark-card live" in rc.stdout
