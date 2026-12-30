"""Wave 1419: adversarial-guardrail-rag-eval exec-summary gains a Bottom
line move (was 300/300 words, five moves), trimmed to <=300 with all
pinned CS 35 numbers preserved. Page has 0 tables, so mobile table
scroll is pinned via the global style.css rule; no .tw added/removed."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "adversarial-guardrail-rag-eval.html").read_text(encoding="utf-8")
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
    for num in ["CS 35", "cs34-guardrail-rag-eval/v1", "qwen4-35b-a3b-uncensored",
                "$0.00", "P/R/F1 = 1.000", "30 synthetic cases", "6/9", "0.6667",
                "0/12", "2,869", "1.56 / 2.639 / 5.567 s", "0.1667", "8/12",
                "max_tokens=256", "direct_override", "5 cases, 9 sentences"]:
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
