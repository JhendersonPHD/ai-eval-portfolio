"""Wave 1354: focusable table wrappers are labelled regions; exec summaries labelled."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_twg_table_wraps_are_labelled_regions():
    html = (ROOT / "site" / "table-wrap-grid-lazy-button-type-lab.html").read_text(encoding="utf-8")
    wraps = re.findall(r'<div class="twg-table-wrap"[^>]*>', html)
    assert len(wraps) == 6, wraps
    for w in wraps:
        assert 'tabindex="0"' in w and 'role="region"' in w and 'aria-label=' in w, w

def test_exec_summaries_are_labelled():
    for p in sorted((ROOT / "site").glob("*.html")) + sorted((ROOT / "site" / "case-studies").glob("*.html")):
        h = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'<section[^>]*class="[^"]*exec-summary[^"]*"[^>]*>', h):
            assert 'aria-label=' in m.group(0) or 'aria-labelledby=' in m.group(0), (p.name, m.group(0))
