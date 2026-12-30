"""Wave 1350: index exec-summary clarity (5 labelled moves, <=300 words)
and mobile table scroll pins."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")

def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', INDEX, re.S)
    assert m, "no index exec-summary"
    return m.group(0)

def test_exec_summary_five_moves_and_budget():
    block = _exec()
    for label in ["<strong>What:</strong>", "<strong>Evidence:</strong>",
                  "<strong>So what:</strong>", "<strong>Boundary:</strong>",
                  "<strong>Next:</strong>"]:
        assert label in block, label
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    assert "GlassThorn" not in block and "Probate" not in block

def test_exec_summary_paragraph_spacing():
    assert ".exec-summary>p:not(:first-of-type){margin:0 0 8px;line-height:1.55}" in CSS

def test_mobile_bare_tables_scroll_with_sticky_header():
    block = CSS[CSS.index("main table:not(.tw table)"):CSS.index(".exec-summary{padding:12px 14px")]
    assert "overflow-x:auto" in block and "overscroll-behavior-x:contain" in block
    assert "thead th{position:sticky;top:0" in block
    assert ".exec-summary{padding:12px 14px;margin:16px auto}" in CSS
