"""W1006: benchmark-card footnote is tests/-scoped (6,871 live), not bare root.

Distinct from W1521 (stamped-number pin) and W997 (bare 24,507 collect).
Live scoped collect measured 2026-12-31: 6,871 in tests/ + 5 matcher = 6,876.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_benchmark_card_scope_w1006 as scope  # noqa: E402

FOOTNOTE = "6,871 in tests/ + 5 in matcher-bench/tests, measured 2026-12-31"


def test_all_five_pages_and_json_carry_scoped_footnote():
    for page in scope.PAGES:
        assert FOOTNOTE in (ROOT / page).read_text(), page
    data = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    assert data["footnote"] == {"matcher_bench_collected": 5, "measured_date": "2026-12-31",
                                "tests_collected": 6871, "total_collected": 6876}


def test_html_json_agree_without_live_collect():
    assert scope.check(ROOT, live=False) == []


def test_live_scoped_collect_matches_footnote():
    assert scope.check(ROOT, live=True) == []
