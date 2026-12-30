"""Wave 421 — scripts/check_stub_disclosure_parity.py gates the card copy.

W882 disclosed CS 05/CS 06 as aggregate-only stubs (SUMMARY 3 -> 5) and
only the prose moved: the `(3 stubs)` chips and the interview-mode stats
block (5 reproduced / 0 stubs) silently lied. These tests pin the gate's
source parse, its canned-page laws, and its zero-findings verdict on the
live tree.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.check_stub_disclosure_parity import (  # noqa: E402
    ROOT, check_page, check_root, load_registry, main,
)

GOOD = ('<span>36 studies (5 stubs) · 14/14 harnesses</span>'
        '<div class=n>14</div><div class=l>reproduced byte-for-byte by the offline runner</div>'
        '<div class=n>5</div><div class=l>disclosed stubs (aggregate ships, raw does not)</div>'
        '<strong>5 disclosed aggregate-only stubs</strong> '
        '<strong>5 aggregate-only stubs</strong>')


def test_live_registry_is_5_stubs_14_reproduced():
    stubs, reproduced, ids = load_registry(ROOT)
    assert stubs == 5 and reproduced == 14
    assert ids == ["cs01", "cs02", "cs04", "cs05", "cs06"]


def test_good_fixture_passes():
    assert check_page(GOOD, 5, 14) == []


def test_stale_chip_and_stats_flagged():
    issues = check_page(
        GOOD.replace("(5 stubs)", "(3 stubs)")
            .replace('<div class=n>14</div><div class=l>reproduced',
                     '<div class=n>15</div><div class=l>reproduced')
            .replace('<div class=n>5</div><div class=l>disclosed stubs',
                     '<div class=n>0</div><div class=l>disclosed stubs'),
        5, 14)
    assert any("stub chip says (3 stubs)" in i for i in issues)
    assert any("says 15, runner gives 14" in i and "reproduced" in i for i in issues)
    assert any("says 0, runner gives 5" in i and "disclosed stubs" in i for i in issues)
    assert len(issues) == 3


def test_stale_prose_flagged():
    issues = check_page(GOOD.replace("5 aggregate-only stubs",
                                     "3 aggregate-only stubs"), 5, 14)
    assert issues == ["prose says 3 aggregate-only stubs, runner discloses 5"]


def test_live_tree_has_zero_findings():
    assert check_root(ROOT) == {}


def test_cli_exit_codes(tmp_path):
    assert main(["--root", str(ROOT)]) == 0
    (tmp_path / "run_all_benchmarks.py").write_text(
        "BENCHMARKS: list = [{'id': 'cs10'}]\n"
        "ANALYSIS_BENCHMARKS: list = []\n"
        "STUB_STUDIES: list = ['cs01', 'cs02']\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("x (3 stubs) y", encoding="utf-8")
    (tmp_path / "site").mkdir()
    assert main(["--root", str(tmp_path)]) == 1
