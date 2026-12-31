import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_footnote_pinned_w398 import check_page, main  # noqa: E402


GOOD = ('<section class="exec-summary"><p><strong>Bottom line:</strong> '
        '498 pinned offline checks, re-runnable.</p></section>'
        '<p>Footnote: 498 is the pinned offline-check subset verified 2026-12-31.</p>')




def test_good_page_passes():
    issues, pinned = check_page(GOOD)
    assert issues == [] and pinned == "498"


def test_exec_with_wrong_count_drifts():
    issues, _ = check_page(GOOD.replace("498 pinned", "499 pinned"))
    assert issues == ["exec-summary does not carry Footnote pinned count 498"]


def test_missing_footnote_drifts():
    issues, pinned = check_page(GOOD.split("<p>Footnote")[0])
    assert issues == ["Footnote pinned count missing"] and pinned is None


def test_real_site_ok():
    assert main([]) == 0
