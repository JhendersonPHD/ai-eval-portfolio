"""Wave 383 — print-checklist 44-row table gets the W567 scrollport law.

Distinct from W374 (every table wrapped) and W567 site-wide scan: this
page loads no shared sheet, so the cap+print-uncap lives in its own
linked print-checklist.css and the wrapper carries data-long-table="1".
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "print-checklist.html").read_text()
CSS = (ROOT / "site" / "print-checklist.css").read_text()


def test_wrapper_tagged_and_keyboard_focusable():
    m = re.search(r'<div class="tw"[^>]*data-long-table="1"[^>]*>', PAGE)
    assert m, "44-row .tw wrapper must carry data-long-table=1"
    assert 'tabindex="0"' in m.group(0)
    assert 'role="region"' in m.group(0) and "aria-label=" in m.group(0)


def test_sheet_linked_and_rules_present():
    assert '<link rel="stylesheet" href="print-checklist.css">' in PAGE
    assert ".tw[data-long-table]{max-height:min(480px,70vh);overflow-y:auto" in CSS
    assert ".tw[data-long-table]{max-height:none;overflow:visible}" in CSS


def test_cap_screen_guarded_and_uncap_in_print():
    assert "@media screen" in CSS.split(".tw[data-long-table]{max-height:min")[0]
    assert "@media print" in CSS.split(".tw[data-long-table]{max-height:none")[0]
