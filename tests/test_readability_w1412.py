"""Wave 1412: test-time-compute-memory-eval exec-summary carries the five
labelled moves (BLUF + What/Evidence/So what/Boundary/Next), within the
300-word budget, air-gapped. Page has 0 tables, so mobile table scroll is
pinned via the global style.css rule."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "test-time-compute-memory-eval.html").read_text(encoding="utf-8")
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
    for num in ["307", "559,927", "47.9%", "38.9%", "+9.0 pp", "61.1%",
                "55.6%", "70.2%", "65.4%", "57/75", "76.0%", "50.0%",
                "90.0%", "100.0% at 32k", "46.52", "13.3", "5.0%",
                "3.29", "12/12", "4,982", "1,512", "-69.6%"]:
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
