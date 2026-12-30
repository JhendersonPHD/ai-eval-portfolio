"""Wave 197 pins — exec-summary clarity + mobile table scroll."""
import re
from pathlib import Path

ROOT = Path(__file__).parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
INDEX = (ROOT / "site" / "index.html").read_text(encoding="utf-8")

def test_exec_summary_plain_language_structure():
    m = re.search(r'<section class="exec-summary".*?</section>', INDEX, re.S)
    assert m, "exec-summary missing from index"
    for label in ["<strong>What:</strong>", "<strong>Evidence:</strong>", "<strong>Boundary:</strong>"]:
        assert label in m.group(0), label
    assert 'href="proof-matrix.html"' in m.group(0)  # next step
    assert "GlassThorn" not in m.group(0)  # air-gap

def test_mobile_table_scroll_and_exec_summary_hardening():
    assert "main table:not(.tw table):not(.oc-wrap table):not(.ar-scroll table):not(.ck-table-wrap table){display:block;overflow-x:auto" in CSS  # Wave 200/204: bare tables at any depth, wrapped excluded
    assert ".exec-summary{padding:12px 14px;margin:16px auto}" in CSS
    assert ".exec-summary{border-left:3px solid var(--accent)}" in CSS
    assert ".exec-summary{break-inside:avoid;page-break-inside:avoid}" in CSS
