"""Wave 1401: eval-pipeline-production exec-summary carries the five
labelled moves (BLUF + What/Evidence/So what/Boundary/Next), within
the 300-word budget, air-gapped. All 9 tables are .tw-wrapped for
mobile scroll; the global style.css rule is pinned as backstop."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "eval-pipeline-production.html").read_text(encoding="utf-8")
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
    assert "646 of 646" in block and "20/20" in block and "0%" in block
    assert "23/23" in block and "20/23" in block and "17/23" in block


def test_exec_summary_air_gap_and_tables_wrapped():
    block = _exec()
    assert PAGE.count("<table") == 9
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block
    for m in re.finditer(r"<table", PAGE):
        assert re.search(r"<div class=['\"]tw['\"][^>]*>\s*$",
                         PAGE[max(0, m.start() - 250):m.start()]), m.start()


def test_mobile_table_scroll_global_rule():
    assert "main table:not(.tw table)" in CSS
    assert "display:block;overflow-x:auto" in CSS
    assert "thead th{position:sticky" in CSS
