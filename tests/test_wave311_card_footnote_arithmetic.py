import importlib.util, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_card_footnote_arithmetic", ROOT / "scripts" / "check_card_footnote_arithmetic.py")
m = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(m)

GOOD = ("498 is the pinned offline-check subset verified 2026-12-30; "
        "498 passed (0 failed, 0 network calls); "
        "5,862 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30")


def test_good_page_parses_and_passes():
    assert m.parse_page(GOOD) == (498, 5862, 5, "2026-12-30")
    issues, key = m.check_page(GOOD)
    assert issues == [] and key == (498, 5862, 5, "2026-12-30")


def test_expect_mismatch_and_pinned_over_collect():
    issues, _ = m.check_page(GOOD.replace("498 passed", "499 passed"))
    assert any("Expect 499" in i for i in issues)
    issues, _ = m.check_page(GOOD.replace("5,862 in tests/", "400 in tests/"))
    assert any("exceeds bare collect" in i for i in issues)


def test_missing_pieces_and_date_drift():
    assert m.check_page("nothing here")[0]
    issues, _ = m.check_page(GOOD.replace("verified 2026-12-30", "verified 2026-12-29"))
    assert any("date" in i for i in issues)


def test_live_five_pages_agree():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_card_footnote_arithmetic.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    # W581: format-anchored, not value-frozen — restamp waves move the census
    # every day (5954 -> 6242 -> 6317 -> 6320 while this file slept), and the
    # gate itself enforces five-page agreement on the key; the frozen literal
    # was rot, not a law (same defect class W437 swept in test files).
    assert re.search(r"498 pinned, \d[\d,]*\+5 collect", r.stdout), r.stdout
