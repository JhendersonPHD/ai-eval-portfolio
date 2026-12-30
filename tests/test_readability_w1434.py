"""Wave 1434: proof-matrix exec-summary gains Bottom line (was 145 words,
five moves); all 6 tables already .tw-wrapped, pinned."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "proof-matrix.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)


def test_exec_summary_six_moves_in_order_and_budget():
    block = _exec()
    labels = ["Bottom line", "What", "Evidence", "So what", "Boundary", "Next"]
    idx = [block.find(f"<strong>{k}:</strong>") for k in labels]
    assert all(i >= 0 for i in idx), idx
    assert idx == sorted(idx), idx
    assert block.count("<strong>Next:</strong>") == 1
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300


def test_bottom_line_is_first_paragraph_after_heading():
    block = _exec()
    after_h2 = block.split("</h2>", 1)[1]
    assert after_h2.lstrip().startswith("<p><strong>Bottom line:</strong>"), after_h2[:80]


def test_exec_summary_numbers_preserved_and_air_gap():
    block = _exec()
    for num in ["36 case studies", "14/14", "498 pinned offline checks"]:
        assert num in block, num
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block


def test_tables_scroll_wrapped_and_css():
    assert PAGE.count("<table") == 6
    assert PAGE.count('class="tw" tabindex="0"') == 6
    for m in re.finditer(r"<table", PAGE):
        assert 'tabindex="0"' in PAGE[max(0, m.start() - 200):m.start()]
    assert ".tw{overflow-x:auto" in CSS
    assert "main table:not(.tw table)" in CSS
