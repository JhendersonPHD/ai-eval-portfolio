"""Wave 412 (mm2): the five published cards stay in the sanctioned updater's
canonical form — one footnote tuple per page, the same tuple on every page,
the W289 date law (pinned-subset verified date == collect measured date), and
`ops/update_benchmark_counts.sync_text` a no-op on every real page.

Rot-proof by construction: no count is hard-coded, so this never needs a
re-pin. What it catches is the failure `check_benchmark_card --live` cannot
see cheaply — a sibling wave hand-editing ONE occurrence of a footnote (or a
half-applied re-stamp) on one page. `--live` only notices after the next slow
collect, and only if the collect itself moved.

Distinct from mm4/neon's CI bucket: this pins the footnote/date invariants of
the published HTML, not the runner's CI behaviour.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops"))
import update_benchmark_counts as upd  # noqa: E402

PAGES = upd.PAGES  # the sanctioned list itself, so a new card page is covered


def _pages():
    return {p: (ROOT / p).read_text(encoding="utf-8") for p in PAGES}


def _tuples(text):
    """Every collect-count footnote tuple on the page (a page may carry more
    than one: the card Footnote plus an Evidence paragraph)."""
    return set(upd.FOOT_RE.findall(text))


def test_every_card_page_carries_the_footnote():
    for page, text in _pages().items():
        assert _tuples(text), f"no collect-count footnote on {page}"


def test_footnote_is_identical_within_and_across_pages():
    seen = {page: _tuples(text) for page, text in _pages().items()}
    for page, tuples in seen.items():
        assert len(tuples) == 1, f"{page} carries disagreeing footnotes: {tuples}"
    assert len(set().union(*seen.values())) == 1, seen


def test_w289_date_law_holds_on_every_page():
    # check_benchmark_card fails any card whose two dates differ; assert the
    # law directly so a half re-stamp is caught without the 25s live collect.
    for page, text in _pages().items():
        measured = next(iter(_tuples(text)))[4]
        verified = upd.VERIFIED_RE.search(text)
        assert verified, f"{page} lost the pinned-subset verified date"
        assert verified.group(2) == measured, page


def test_sync_text_is_a_no_op_on_every_real_page():
    # Canonical form: feeding each page its own stamped tuple back through the
    # sanctioned updater must change nothing. Hand-edited or partially
    # re-stamped markup breaks this immediately.
    for page, text in _pages().items():
        count, _sep, matcher, _sep2, measured = next(iter(_tuples(text)))
        assert upd.sync_text(text, count, matcher, measured) == text, page


def test_hand_edited_count_is_detected():
    text = _pages()[PAGES[0]]
    count, _sep, matcher, _sep2, measured = next(iter(_tuples(text)))
    assert upd.sync_text(text, "5,001", matcher, measured) != text
