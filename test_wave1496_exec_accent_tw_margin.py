"""Wave 1496 et1: exec-summary accent rail + .tw scroll-margin; lead evidence present."""
from __future__ import annotations
import re
from pathlib import Path
ROOT = Path(__file__).parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")

def test_wave1496_css_block():
    assert CSS.count("Wave 1496 et1") == 1
    block = CSS[CSS.index("Wave 1496 et1"):]
    assert ".exec-summary{border-top:3px solid var(--accent)}" in block
    assert ".tw{scroll-margin-top:84px}" in block

def test_exec_lead_carries_a_number():
    pages = sorted((ROOT / "site" / "case-studies").glob("*.html"))
    assert len(pages) >= 6
    for p in pages:
        m = re.search(r'<section class="exec-summary"[^>]*>(.*?)</section>', p.read_text(), re.S)
        assert m, p.name
        lead = re.findall(r"<p>(.*?)</p>", m.group(1), re.S)[0]
        assert re.search(r"\d", lead), p.name

def test_tw_tables_have_row_headers():
    for p in sorted((ROOT / "site" / "case-studies").glob("*.html")):
        tables = re.findall(r'<div class="tw".*?</table>', p.read_text(), re.S)
        assert tables, p.name
        for tb in tables:
            assert 'scope="row"' in tb, p.name
