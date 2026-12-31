"""W1549: the sanctioned updater must move the `= T total` literal with the tuple.

Reproduced live 2026-12-31: `ops/update_benchmark_counts.py` re-stamped the
five card pages 6,781 -> 6,819 (+5 matcher) but FOOT_RE stops at the
`measured <date>` group, so the derived total stayed `= 6,814 total` on every
page — the exact shape check_footnote_scope_truth_w592.py rejects
(`stamped "= T total" != n+m`). The 6,814 figure had to be hand-fixed to 6,824
in a follow-up pass, which is the hand-edit moving target W536 exists to kill.
These fixtures pin the cure without running pytest collect: a total literal is
rewritten to the components' sum, a stale mismatched total is corrected even
when the tuple is already current, unrelated "N total" prose is never touched,
and a fully-consistent page is a no-op.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "w1549_updater", ROOT / "ops" / "update_benchmark_counts.py")
updater = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(updater)

LINE = ("<p>Boundary: 498 is the pinned offline-check subset only; bare "
        "collection counts more ({n} in tests/ + 5 in matcher-bench/tests, "
        "measured 2026-12-31) = {t} total &mdash; re-run the 3 commands.</p>")


def test_stale_total_is_rewritten_with_the_tuple():
    page = LINE.format(n="6,781", t="6,786")
    out = updater.sync_text(page, "6,819")
    assert "6,819 in tests/ + 5 in matcher-bench/tests" in out
    assert "= 6,824 total" in out
    assert "6,786" not in out and "6,781" not in out


def test_correct_tuple_stale_total_is_still_fixed():
    # the exact broken state the live run produced: components current,
    # total from the previous stamp
    page = LINE.format(n="6,819", t="6,814")
    out = updater.sync_text(page, "6,819")
    assert "= 6,824 total" in out


def test_consistent_page_is_a_no_op():
    page = LINE.format(n="6,819", t="6,824")
    assert updater.sync_text(page, "6,819") == page
    assert updater.sync_text(page, "6,819", "5", "2026-12-31") == page


def test_unrelated_total_prose_untouched():
    page = ("<p>12 datasets in total across the suite.</p>"
            "<p>More (6,000 in tests/ + 5 in matcher-bench/tests, "
            "measured 2026-12-30) = 6,005 total</p>")
    out = updater.sync_text(page, "6,100")
    assert "12 datasets in total" in out
    assert "= 6,105 total" in out


def test_page_without_total_literal_unchanged_by_total_step():
    # W536 fixture shape: tuple, no `= T total` clause
    page = "<p>pytest -q collects more (5,220 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30) &mdash; re-run.</p>"
    out = updater.sync_text(page, "5,999")
    assert "5,999 in tests/" in out and "5,220" not in out
    assert "&mdash; re-run." in out
