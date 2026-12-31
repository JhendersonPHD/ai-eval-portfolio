"""W934: case-study exec-summary order + mobile table scroll invariants.

W876 wrapped tables; W559 flagged long tables. This pins both across all
6 case-study pages, and the What->Evidence->Boundary->Next exec order
(W869 caught the qwen page's extra "Bottom line" lead breaking it).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "site" / "case-studies"
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _pages():
    return sorted(CS.glob("*.html"))


def test_every_table_wrapped_for_mobile_scroll():
    assert _pages(), "no case-study pages"
    for page in _pages():
        h = page.read_text(encoding="utf-8")
        tables = len(re.findall(r"<table\b", h))
        assert tables, page.name
        for m in re.finditer(r'<div class="tw"([^>]*)>\s*<table', h):
            attrs = m.group(1)
            assert 'tabindex="0"' in attrs, page.name
            assert 'role="region"' in attrs, page.name
            assert 'aria-label="Scrollable data table:' in attrs, page.name
        # every table is the first child of a .tw wrapper
        assert len(re.findall(r'<div class="tw"[^>]*>\s*<table', h)) == tables, page.name


def test_long_tables_flagged_for_capped_scrollport():
    for page in _pages():
        h = page.read_text(encoding="utf-8")
        for m in re.finditer(r'<div class="tw"([^>]*)>\s*<table.*?</table>', h, re.S):
            if m.group(0).count("<tr") >= 11:
                assert 'data-long-table="1"' in m.group(1), page.name


def test_exec_summary_order_and_caps():
    for page in _pages():
        h = page.read_text(encoding="utf-8")
        m = re.search(r'<section class="exec-summary".*?</section>', h, re.S)
        assert m, page.name
        labels = re.findall(r"<strong>(What|Evidence|Boundary|Next):</strong>", m.group(0))
        assert labels[:4] == ["What", "Evidence", "Boundary", "Next"], (page.name, labels)
        first = re.findall(r"<p>(.*?)</p>", m.group(0), re.S)[0]
        assert len(re.sub(r"<[^>]+>", " ", first).split()) <= 35, page.name


def test_tw_css_scrollport_rules_present():
    assert ".tw{overflow-x:auto" in CSS
    assert ".tw.max-h,.tw[data-long-table]{max-height:min(480px,70vh)" in CSS
    assert ".tw thead th{position:sticky" in CSS
