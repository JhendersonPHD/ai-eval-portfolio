"""Wave 200 — bare-table mobile scroll scoped; exec-summary long tokens wrap."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
INDEX = (ROOT / "site" / "index.html").read_text(encoding="utf-8")

def test_bare_tables_scroll_but_wrapped_tables_keep_table_semantics():
    block = CSS[CSS.index("main table:not(.tw table)"):CSS.index(".exec-summary{padding:12px 14px")]
    assert "main table:not(.tw table)" in block and ":not(.oc-wrap table)" in block
    assert "main table{" not in block  # old blanket rule would block-ify .tw tables
    assert "overflow-x:auto" in block and "scrollbar-width:thin" in block
    assert "box-shadow:inset -14px 0 14px" in block  # scroll cue

def test_exec_summary_long_tokens_wrap_and_structure_unchanged():
    assert ".exec-summary a{overflow-wrap:anywhere}" in CSS
    assert ".exec-summary code{overflow-wrap:anywhere;word-break:break" in CSS or ".exec-summary code{overflow-wrap:anywhere;word-break:break-word}" in CSS
    m = re.search(r'<section class="exec-summary".*?</section>', INDEX, re.S)
    assert m
    for label in ["<strong>What:</strong>", "<strong>Evidence:</strong>", "<strong>Boundary:</strong>"]:
        assert label in m.group(0)
    assert "GlassThorn" not in m.group(0)  # L2/L3 air-gap

def test_wrapped_tables_remain_keyboard_focusable():
    assert 'class="tw" tabindex="0"' in INDEX
