"""Wave 1557: mcp_recovery_scorer hardening — max_attempts type, empty
latency guard. Synthetic fixtures only."""
import sys
from pathlib import Path

import pytest

OSS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mcp_recovery_scorer as mrs  # noqa: E402


def test_max_attempts_must_be_int():
    ep = [{"task_id": "t", "attempts": [{"ok": True}]}]
    for bad in (True, 2.5, "3", None, 0, -1):
        with pytest.raises(ValueError, match="max_attempts"):
            mrs.score_episodes(ep, max_attempts=bad)
    assert mrs.score_episodes(ep, max_attempts=1)["total"] == 1


def test_empty_latency_summary_all_zero():
    assert mrs._latency_summary([]) == {
        "count": 0, "mean": 0.0, "min": 0.0, "max": 0.0,
        "p50": 0.0, "p90": 0.0, "p99": 0.0}
