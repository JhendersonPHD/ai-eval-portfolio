"""Wave 803 pins — exec-summary clarity + mobile table scroll (ft5)."""
import re
from pathlib import Path

ROOT = Path(__file__).parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
INDEX = (ROOT / "site" / "index.html").read_text(encoding="utf-8")


def test_every_table_in_focusable_scroll_wrapper():
    tables = len(re.findall(r"<table", INDEX))
    wrapped = len(re.findall(r'class="[^"]*(?:tw|oc-wrap)[^"]*" tabindex="0"[^>]*aria-label="[^"]*scrollable"', INDEX))
    assert tables == wrapped, f"{wrapped} focusable wrappers for {tables} tables"
    assert 'class="tw">' not in INDEX and 'class="oc-wrap">' not in INDEX


def test_oc_wrap_scrolls_at_all_widths():
    assert ".oc-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;" in CSS
    assert re.search(r"\.tw:focus-visible,\.oc-wrap:focus-visible[^{]*\{outline:2px solid var\(--accent\)", CSS)
    # W197 mobile fallback retained
    assert "main table:not(.tw table):not(.oc-wrap table):not(.ar-scroll table):not(.ck-table-wrap table){display:block;overflow-x:auto" in CSS


def test_exec_summary_unchanged_plain_language_and_air_gap():
    m = re.search(r'<section class="exec-summary".*?</section>', INDEX, re.S)
    assert m
    for label in ["<strong>What:</strong>", "<strong>Evidence:</strong>", "<strong>So what:</strong>", "<strong>Boundary:</strong>"]:
        assert label in m.group(0)
    assert "36 case studies" in m.group(0) and "14/14" in m.group(0) and "498" in m.group(0)
    assert "GlassThorn" not in m.group(0) and "ZWork" not in m.group(0)
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", m.group(0))
    assert ".exec-summary p:last-child{margin-bottom:0}" in CSS
