"""Wave 1417: citation-entailment-pareto exec-summary gains a Bottom line
move (was 300/300 words, five moves), trimmed to <=300 with all pinned
numbers preserved. Page has 0 tables, so mobile table scroll is pinned
via the global style.css rule; no .tw wrappers added or removed."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "citation-entailment-pareto.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)


def test_exec_summary_six_moves_and_budget():
    block = _exec()
    for label in ["<strong>Bottom line:</strong>", "<strong>What:</strong>",
                  "<strong>Evidence:</strong>", "<strong>So what:</strong>",
                  "<strong>Boundary:</strong>", "<strong>Next:</strong>"]:
        assert label in block, label
    assert block.count("<strong>Next:</strong>") == 1
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    for num in ["4 cached queries", "32 passages", "24 claims", "16 gold, 8 planted",
                "d=1..8", "5f1caeabc62c09663bda5f7327c2038c", "0.125 → 1.0",
                "q1p2@p1 0.333", "q2p1@p2 0.700", "q4p1@p2 0.429", "+64%",
                "{d1, d5, d6, d7, d8}", "{d2, d3, d4}", "12,496 ms",
                "1,360–2,368 ms", "8/24 = 0.3333", "0.250", "0.30"]:
        assert num in block, num


def test_exec_summary_air_gap_and_no_tables():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block
    assert PAGE.count("<table") == 0
    assert PAGE.count('class="tw"') == 0


def test_mobile_table_scroll_global_rule():
    assert "main table:not(.tw table)" in CSS
    assert "display:block;overflow-x:auto" in CSS
    assert "thead th{position:sticky" in CSS
