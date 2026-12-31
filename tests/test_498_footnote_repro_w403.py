import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_498_footnote_repro_w403 import check_page, main  # noqa: E402

GOOD = ("<p>498 tests pass.</p><p>Footnote: 498 is the pinned "
        "offline-check subset verified 2026-12-31.</p>"
        "<pre><code>pytest -q</code></pre>")


def test_good_page_passes():
    assert check_page(GOOD) == []


def test_no_498_no_requirement():
    assert check_page("<p>42 tests pass.</p>") == []


def test_missing_footnote_and_repro_drifts():
    assert check_page("<p>498 tests pass.</p>") == [
        "498 printed without 'pinned offline-check subset' footnote",
        "498 printed without 'verified 2026-12-31' footnote date",
        "498 printed without a <pre> containing pytest"]


def test_real_site_ok():
    assert main([]) == 0
