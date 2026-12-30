"""Wave 204 — mobile table scroll covers any depth; exec-summary verify link."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
INDEX = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
GUIDE = (ROOT / "site" / "eval-reproduction-guide.html").read_text(encoding="utf-8")

def test_table_scroll_rule_covers_any_depth_not_just_direct_children():
    assert "main table:not(.tw table):not(.oc-wrap table):not(.ar-scroll table):not(.ck-table-wrap table)" in CSS
    assert "main section > table" not in CSS and "main div > table" not in CSS

def test_exec_summary_links_both_verify_paths():
    m = re.search(r'<section class="exec-summary".*?</section>', INDEX, re.S)
    assert m and 'href="proof-matrix.html"' in m.group(0)
    assert 'href="eval-reproduction-guide.html"' in m.group(0)
    assert "GlassThorn" not in m.group(0)

def test_guide_exec_summary_labels_intact():
    m = re.search(r'<section class="exec-summary".*?</section>', GUIDE, re.S)
    assert m
    for label in ["<strong>What:</strong>", "<strong>How:</strong>", "<strong>Why trust it:</strong>"]:
        assert label in m.group(0), label
