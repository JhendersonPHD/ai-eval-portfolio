"""Wave 1424: exec-brief-grant-evidence-budget-lab gains a six-move
exec-summary (was none); all 6 tables already scroll-wrapped
(4 .ebg-table-wrap + 2 .tw) — pinned, not re-wrapped."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "exec-brief-grant-evidence-budget-lab.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "exec-brief-grant-evidence-budget-lab.css").read_text(encoding="utf-8")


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
    for num in ["18", "5,673", "4,642", "1,031", "127", "20", "96",
                "13", "6/6", "135", "2026-12-25"]:
        assert num in block, num


def test_exec_summary_air_gap_and_tables_wrapped():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block
    assert PAGE.count("<table") == 6
    assert PAGE.count('class="ebg-table-wrap"') == 4
    assert PAGE.count('class="tw"') == 2
    # every table sits inside a scroll wrapper
    for m in re.finditer(r"<table", PAGE):
        assert re.search(r'(ebg-table-wrap|class="tw")', PAGE[max(0, m.start()-200):m.start()])


def test_mobile_table_scroll_css():
    assert ".ebg-table-wrap" in CSS and "overflow-x: auto" in CSS
    assert ".tw{overflow-x:auto" in (ROOT / "site" / "style.css").read_text(encoding="utf-8")
