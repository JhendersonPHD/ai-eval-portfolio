"""Wave 346 — update_benchmark_counts sync_text: counts + dates move together."""
import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ubc_w346", ROOT / "ops/update_benchmark_counts.py")
ubc = importlib.util.module_from_spec(spec)
sys.modules["ubc_w346"] = ubc
spec.loader.exec_module(ubc)

TEXT = ("Footnote: 498 is the pinned offline-check subset verified 2026-12-30; "
        "bare pytest -q collects more (6,081 in tests/ + 5 in matcher-bench/tests, "
        "measured 2026-12-30) — re-run. Keep this prose intact.")


def test_sync_updates_count_and_both_dates():
    out = ubc.sync_text(TEXT, "6,097", "5", "2026-12-31")
    assert "6,097 in tests/ + 5 in matcher-bench/tests, measured 2026-12-31" in out
    assert "verified 2026-12-31" in out
    assert "6,081" not in out and "2026-12-30" not in out
    assert "Keep this prose intact." in out


def test_sync_without_today_keeps_dates():
    out = ubc.sync_text(TEXT, "6,097", "5")
    assert "6,097 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30" in out
    assert "verified 2026-12-30" in out


def test_sync_idempotent_at_current_count():
    assert ubc.sync_text(TEXT, "6,081", "5", "2026-12-30") == TEXT


def test_live_check_in_sync():
    r = subprocess.run([sys.executable, "ops/update_benchmark_counts.py", "--check"],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "IN SYNC" in r.stdout
