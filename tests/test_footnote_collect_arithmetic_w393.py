"""Wave 393 — footnote collect arithmetic."""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "w393", ROOT / "scripts" / "check_footnote_collect_arithmetic_w393.py")
W = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(W)

GOOD = ("Footnote: 498 is the pinned offline-check subset verified 2026-12-31; "
        "bare pytest -q collects more (6,592 in tests/ + 5 in matcher-bench/tests, "
        "measured 2026-12-31) = 6,597 total")


def test_good_footnote_clean():
    assert W.check_page(GOOD) == []


def test_sum_mismatch_flagged():
    issues = W.check_page(GOOD.replace("= 6,597 total", "= 6,596 total"))
    assert any("arithmetic" in i for i in issues), issues


def test_pinned_exceeds_total_flagged():
    issues = W.check_page(GOOD.replace("Footnote: 498", "Footnote: 7,000"))
    assert any("exceeds" in i for i in issues), issues


def test_missing_lines_flagged():
    issues = W.check_page("no footnote here")
    assert issues == ["collect line missing", "pinned footnote missing"], issues


def test_real_site_clean():
    rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_footnote_collect_arithmetic_w393.py")],
                        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout
    assert rc.stdout.count("OK  site/") == 5
