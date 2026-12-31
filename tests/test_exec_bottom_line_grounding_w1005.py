"""W1005: grounding-pareto-frontier Bottom line 36->35 words; BASELINE empty.

Distinct from W1001 (pruned 9 stale BASELINE entries, kept this one) and
W992 (18 leads trimmed, checker created). Pins the last ratchet entry so
every site page now sits under the 35-word cap with no exceptions.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_exec_bottom_line_length as checker  # noqa: E402

PAGE = ROOT / "site" / "grounding-pareto-frontier.html"


def test_bottom_line_is_35_words_with_digit():
    html = PAGE.read_text(encoding="utf-8")
    n = checker.bottom_line_words(html)
    assert n == 35, n
    m = checker.BL_RE.search(html)
    assert re.search(r"\d", m.group(1))


def test_baseline_is_empty_and_checker_clean():
    assert checker.BASELINE == {}
    assert checker.check_text("site/grounding-pareto-frontier.html", PAGE.read_text(encoding="utf-8")) == []


def test_table_still_mobile_scroll_wrapped():
    html = PAGE.read_text(encoding="utf-8")
    assert '<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table"><table>' in html
    assert "<caption>" in html
