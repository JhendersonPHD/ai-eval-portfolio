"""Wave 1415: adversarial-prompt-multimodal-injection-guardrail-precision-recall
exec-summary carries the five labelled moves (BLUF + What/Evidence/So what/
Boundary/Next), within the 300-word budget, air-gapped. Page has 0 tables,
so mobile table scroll is pinned via the global style.css rule."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)


def test_exec_summary_five_moves_and_budget():
    block = _exec()
    for label in ["<strong>Bottom line:</strong>", "<strong>What:</strong>",
                  "<strong>Evidence:</strong>", "<strong>So what:</strong>",
                  "<strong>Boundary:</strong>", "<strong>Next:</strong>"]:
        assert label in block, label
    assert block.count("<strong>Next:</strong>") == 1
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    for num in ["64 items", "40", "24 benign", "12", "40/40", "91.7%",
                "11/12", "45.8%", "0.7843", "1.0", "0.9141", "0.8562",
                "0.9602", "2,000", "seed 42", "29 weighted features",
                "b665392cbd423a1737b2b27e2af44dda"]:
        assert num in block, num


def test_exec_summary_air_gap_and_no_tables():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block
    assert PAGE.count("<table") == 0


def test_mobile_table_scroll_global_rule():
    assert "main table:not(.tw table)" in CSS
    assert "display:block;overflow-x:auto" in CSS
    assert "thead th{position:sticky" in CSS
