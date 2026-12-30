"""Wave 220 — benchmark-card footnote re-verified live: `pytest
--collect-only -q tests/` count + matcher-bench/tests = 5 must appear
comma-formatted with a measured date on all four audit-90s cards, with the
SUMMARY expectations line identical everywhere.
W536: the literal count moved to a format pin — equality vs the live
collect is owned by test_benchmark_card_live_count_w821.py, and
ops/update_benchmark_counts.py is the only hand of the number.
W389: the date moved to a pattern pin too — one sibling pinned literal
2026-12-29, another 2026-12-30 (UTC vs PST writes), and no card value
could satisfy both. Freshness is owned by
test_benchmark_card_count_definition_w389.py."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.check_benchmark_card import check_root, PAGES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_all_cards_at_live_count():
    for page in PAGES:
        html = (ROOT / page).read_text(encoding="utf-8")
        assert re.search(r"\d{1,2},\d{3} in tests/ \+ 5 in matcher-bench/tests, measured 2026-12-\d\d", html), page
        assert "SUMMARY: 5 not-reproducible" in html and "14 reproduced" in html, page
    assert check_root(ROOT) == {p: [] for p in [*PAGES, "site/recruiter-benchmark-card.html"]}
