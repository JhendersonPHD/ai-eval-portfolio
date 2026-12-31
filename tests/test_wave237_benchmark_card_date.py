"""Wave 237 — benchmark-card footnote date refreshes with the count.

Previously ops/update_benchmark_counts.py rewrote only the number, so the
`measured <date>` literal went stale while the count coincidentally stayed
right (5,303 on 2026-12-29, still 5,303 on 2026-12-30). Now sync_text
refreshes the date (UTC today by default, --today override) and --check
flags a stale date even when the number matches.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ops.update_benchmark_counts import sync_text  # noqa: E402

FOOT = "collects more (5,303 in tests/ + 5 in matcher-bench/tests, measured 2026-12-29) &mdash; re-run"


def test_sync_text_refreshes_date_and_count():
    out = sync_text(FOOT, "5,304", "5", today="2026-12-30")
    assert "5,304 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30" in out


def test_sync_text_without_today_keeps_date():
    out = sync_text(FOOT, "5,304", "5")
    assert "5,304 in tests/ + 5 in matcher-bench/tests, measured 2026-12-29" in out


def test_sync_text_idempotent_when_current():
    assert sync_text(FOOT, "5,303", "5", today="2026-12-29") == FOOT
