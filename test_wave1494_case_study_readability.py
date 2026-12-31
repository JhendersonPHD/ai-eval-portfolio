"""Wave 1494 et1: case-study readability guard — exec-summary labels, .tw a11y, long-table flags."""
from __future__ import annotations
import re
from pathlib import Path
ROOT = Path(__file__).parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
LABELS = ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]

def _pages():
    return sorted((ROOT / "site" / "case-studies").glob("*.html"))

def test_wave1494_css_block():
    assert CSS.count("Wave 1494 et1") == 1
    block = CSS[CSS.index("Wave 1494 et1"):]
    assert ".exec-summary{break-inside:avoid;page-break-inside:avoid}" in block
    assert ".exec-summary h2{font-size:16px}" in block

def test_exec_summary_six_labels_in_order():
    pages = _pages(); assert len(pages) >= 6
    for p in pages:
        m = re.search(r'<section class="exec-summary".*?</section>', p.read_text(), re.S)
        assert m, p.name
        idx = [m.group(0).find(f"<strong>{l}:") for l in LABELS]
        assert all(i >= 0 for i in idx), (p.name, idx)
        assert idx == sorted(idx), (p.name, idx)

def test_tw_wrappers_a11y_and_long_flag():
    for p in _pages():
        t = p.read_text()
        for m in re.finditer(r'<div class="tw"[^>]*>(.*?)</table>', t, re.S):
            tag = m.group(0)[:m.group(0).find(">") + 1]
            assert all(x in tag for x in ('tabindex="0"', 'role="region"', 'aria-label=')), (p.name, tag)
            rows = len(re.findall(r"<tr", m.group(1)))
            assert ("data-long-table" in tag) == (rows >= 11), (p.name, rows, tag)

def test_no_bare_tables_outside_tw():
    for p in _pages():
        t = re.sub(r'<div class="tw".*?</table>', "", p.read_text(), flags=re.S)
        assert not re.search(r"<table", t), p.name
