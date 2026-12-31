"""W579 mm4: exec-summary measure/anchor re-assert + bare .tw tables keep the table box.

Cascade-grammar pins (stdlib only, no browser): the W811 68ch measure and the
W616 84px scroll-margin were silently overridden by Wave 1311 (78ch, line
~1704) and Wave 1373 (24px, line ~1787); W342's classless-table display:block
rule (line ~136) destroyed the table box of the 93 bare tables inside .tw
wrappers, making W559's sticky thead inert. The fix is one tail block. These
tests pin the tail block, its position after both clobberers, and that the
W342 rule itself stays untouched for the classless tables that genuinely
have no wrapper.
"""
from __future__ import annotations
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _tail_index(needle: str) -> int:
    """Index of needle inside the W579 tail block only."""
    start = CSS.index("W579 (mm4")
    assert needle in CSS[start:], needle
    return start + CSS[start:].index(needle)


def test_w579_block_present_once():
    assert CSS.count("W579 (mm4") == 1


def test_exec_pair_reasserted_last_w613_exact_pin():
    # The exact string test_case_study_readability_w613.py pins must exist
    # again — and inside the W579 block, i.e. after every clobberer.
    assert ".exec-summary{max-width:68ch;scroll-margin-top:84px}" in CSS
    i = _tail_index(".exec-summary{max-width:68ch;scroll-margin-top:84px}")
    assert i > CSS.index("max-width:78ch")            # Wave 1311 width
    assert i > CSS.index(".exec-summary{scroll-margin-top:24px}")  # Wave 1373
    # last .exec-summary max-width/scroll-margin declaration in the file
    for m in re.finditer(r"\.exec-summary\{[^}]*(?:max-width|scroll-margin)[^}]*\}", CSS):
        assert m.start() <= i, m.group(0)


def test_tw_table_display_restored_at_w342_viewport():
    i = _tail_index(".tw>table{display:table")
    assert "@media (max-width:720px){.tw>table{display:table;max-width:none;overflow:visible}}" in CSS
    # must come AFTER W342's classless block rule so it wins the cascade
    assert i > CSS.index("table:not([class]){display:block")


def test_w342_bare_rule_untouched_for_unwrapped_tables():
    # The W342 rule still exists verbatim (102 classless tables with NO
    # wrapper keep their own scroll box); the fix scoped around it, not
    # deleted it.
    assert "table:not([class]){display:block;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}" in CSS


def test_w1496_comment_claim_true_again():
    # W1496 says .tw scroll-margin is "same 84px as .exec-summary's W616
    # scroll-margin" — with the re-assert in place both are 84px.
    assert ".tw{scroll-margin-top:84px}" in CSS
    assert _tail_index(".exec-summary{max-width:68ch;scroll-margin-top:84px}") > 0

def test_w579_rules_are_the_tail_of_the_cascade():
    # The defect class was LATER rules clobbering earlier intent (W1311/W1373
    # after W811/W616). Pin the invariant: after the W579 block nothing may
    # redeclare display on bare tables or max-width/scroll-margin on
    # .exec-summary.
    i = _tail_index(".tw>table{display:table")
    tail = CSS[i:]
    assert "display:block" not in tail
    assert ".exec-summary{" not in tail.replace(
        ".exec-summary{max-width:68ch;scroll-margin-top:84px}", "", 1)

