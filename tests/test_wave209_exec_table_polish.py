"""Wave 209 — exec-summary 498 scoped; bare tables keep sticky headers on mobile."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "site/style.css").read_text(encoding="utf-8")
INDEX = (ROOT / "site/index.html").read_text(encoding="utf-8")

def test_bare_tables_have_sticky_header_in_mobile_block():
    start = CSS.index("main table:not(.tw table)")
    block = CSS[start:CSS.index(".exec-summary{padding:12px 14px", start)]
    assert "thead th{position:sticky;top:0;z-index:1;background:var(--panel2)}" in block
    assert "overflow-x:auto" in block and "display:block" in block

def test_exec_summary_scopes_498_and_keeps_air_gap():
    m = re.search(r'<section class="exec-summary".*?</section>', INDEX, re.S)
    assert m, "exec-summary section missing"
    block = m.group(0)
    assert "498 pinned offline checks" in block
    assert "Audit Me in 90 Seconds footnote" in block
    assert "GlassThorn" not in block and "192.168" not in block
    assert 'href="proof-matrix.html"' in block and 'href="eval-reproduction-guide.html"' in block
