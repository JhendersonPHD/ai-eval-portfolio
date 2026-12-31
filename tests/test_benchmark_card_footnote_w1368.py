"""Wave 1368 (W399 shape-convert): all four benchmark-card footnotes carry
one exact, current string — 498 subset verified and the live collect count
stamped by ops/update_benchmark_counts.py. The collect count moves every
wave, so this pins the SHAPE, today's measured date, and cross-page
equality instead of a hand literal (the literal contradicted the next
stamp: W399 defect). Still prevents the 498 date drifting a day behind
the collect count (w1364)."""
import datetime
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")
FOOT_RE = re.compile(
    r"498 is the pinned offline-check subset verified (\d{4}-\d{2}-\d{2})"
    r"(?:;| &mdash;) bare <code>pytest -q</code> collects more "
    r"\(([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, "
    r"measured (\d{4}-\d{2}-\d{2})\)")


def test_all_four_pages_share_one_current_stamp():
    """W399 shape-convert: pin the stamp SHAPE + freshness + cross-page
    numeric equality (not a hand literal the next updater stamp
    contradicts). The ; / &mdash; prose separator varies per page and is
    updater-invisible, so equality compares (count, matcher, date) only.
    Freshness = measured date within 1 day of today (a stamp is valid for
    the day it was taken; a hard == today pin would go red at UTC midnight
    before the next updater run, adversary W399)."""
    today = datetime.datetime.now(datetime.timezone.utc).date()
    stamps = set()
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        m = FOOT_RE.search(html)
        assert m, name
        measured = datetime.date.fromisoformat(m.group(4))
        assert (today - measured).days <= 1, (name, m.group(4))
        assert m.group(1) == m.group(4), (name, m.group(1), m.group(4))  # 498 date in step
        stamps.add((m.group(2), m.group(3), m.group(4)))
    assert len(stamps) == 1, stamps


def test_audit90_note_holds_the_stamp():
    for name in PAGES:
        html = (SITE / name).read_text(encoding="utf-8")
        m = FOOT_RE.search(html)
        note = re.search(r'audit90-note">(.*?)</p>', html, re.S)
        assert m and note, name
        assert f"{m.group(2)} in tests/ + {m.group(3)} in matcher-bench/tests" in note.group(1), name
