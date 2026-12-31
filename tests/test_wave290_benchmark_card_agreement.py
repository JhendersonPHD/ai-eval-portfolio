"""Wave 290: all four recruiter benchmark cards share one collect footnote."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]
COUNT_RE = re.compile(
    r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured "
    r"(\d{4}-\d{2}-\d{2})")
PINNED_RE = re.compile(
    r"498 is the pinned offline-check subset verified (\d{4}-\d{2}-\d{2})")


def test_all_cards_share_one_collect_footnote():
    found = {}
    for page in PAGES:
        m = COUNT_RE.search((ROOT / page).read_text(encoding="utf-8"))
        assert m, f"{page}: no collect-count footnote"
        found[page] = m.groups()
    assert len(set(found.values())) == 1, found


def test_pinned_subset_date_matches_measured_date():
    for page in PAGES:
        text = (ROOT / page).read_text(encoding="utf-8")
        count, pinned = COUNT_RE.search(text), PINNED_RE.search(text)
        assert count and pinned, page
        assert pinned.group(1) == count.group(3), page
