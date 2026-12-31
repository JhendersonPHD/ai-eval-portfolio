"""Wave 1491 et1: exec-summary lead clarity + .tw mobile scroll hygiene."""
from __future__ import annotations
from pathlib import Path
ROOT = Path(__file__).parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")

def test_wave1491_block_present_and_after_w1311():
    assert CSS.count("Wave 1491 et1") == 1
    assert CSS.index("Wave 1491 et1") > CSS.index("Wave 1311: plain-language executive summary")

def test_exec_lead_reasserted_after_generic_p():
    i = CSS.index("Wave 1491 et1")
    block = CSS[i:]
    assert ".exec-summary>p:first-of-type{font-size:16.5px;line-height:1.65}" in block
    assert ".exec-summary>p:first-of-type>strong{color:var(--accent)}" in block
    assert ".exec-summary{overflow-wrap:anywhere}" in block

def test_tw_scroll_hygiene():
    i = CSS.index("Wave 1491 et1")
    block = CSS[i:]
    assert ".tw{scrollbar-width:thin;scrollbar-color:var(--line2) transparent" in block
    assert "-webkit-overflow-scrolling:touch" in block
    assert "overscroll-behavior-x:contain" in block

def test_case_studies_still_have_exec_and_tw_tables():
    pages = list((ROOT / "site" / "case-studies").glob("*.html"))
    assert len(pages) >= 6
    for p in pages:
        html = p.read_text(encoding="utf-8")
        assert 'class="exec-summary"' in html, p.name
        assert '<div class="tw"' in html, p.name
