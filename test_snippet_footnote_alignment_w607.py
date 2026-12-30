import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "scripts"))
from check_snippet_footnote_alignment import check_page, PAGES

ROOT = Path(__file__).parent
GOOD = ("Expect: <code>498 passed (0 failed, 0 network calls)</code> "
        "Footnote: 498 is the pinned offline-check subset verified 2026-12-30; "
        "bare pytest -q collects more (5,700 in tests/ + 5 in matcher-bench/tests, "
        "measured 2026-12-30)")

def test_good_fixture_aligned():
    assert check_page(GOOD, ROOT) == []

def test_expect_footnote_pinned_mismatch():
    assert check_page(GOOD.replace("498 passed", "499 passed"), ROOT) == [
        "Expect 499 passed != Footnote pinned 498"]

def test_date_drift():
    assert "pinned verified 2026-12-30 != collect measured 2026-12-29" in check_page(
        GOOD.replace("measured 2026-12-30", "measured 2026-12-29"), ROOT)

def test_missing_targets_flagged(tmp_path):
    issues = check_page(GOOD, tmp_path)
    assert "command target missing: run_all_benchmarks.py" in issues
    assert "command target missing: ../build/preflight_publish_audit.py" in issues

def test_all_five_real_pages_aligned():
    for name in PAGES:
        assert check_page((ROOT / "site" / name).read_text(encoding="utf-8"), ROOT) == [], name
