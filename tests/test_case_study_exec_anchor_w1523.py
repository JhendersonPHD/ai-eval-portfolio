#!/usr/bin/env python3
"""W1523: exec-summary anchor target exists on every case study.

style.css (W1509-era comment) promises `#exec-summary` anchor jumps land
under the sticky header via scroll-margin-top, but no section carried
id="exec-summary" — the anchor was dead. Pin: exactly one id per page,
aria-labelledby="exec" retained, h2 id="exec" present.
"""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = sorted((SITE / "case-studies").glob("*.html"))


def test_all_case_studies_found():
    assert len(PAGES) == 6, [p.name for p in PAGES]


def test_exec_summary_has_anchor_id():
    for p in PAGES:
        text = p.read_text(encoding="utf-8")
        assert text.count('id="exec-summary"') == 1, p.name
        assert '<section class="exec-summary" id="exec-summary" aria-labelledby="exec">' in text, p.name


def test_labelledby_target_exists():
    for p in PAGES:
        text = p.read_text(encoding="utf-8")
        assert text.count('id="exec"') == 1, p.name
        assert re.search(r'<h2[^>]*id="exec"', text), p.name


def test_css_keeps_scroll_margin_for_anchor():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    assert ".exec-summary{max-width:68ch;scroll-margin-top:84px}" in css
