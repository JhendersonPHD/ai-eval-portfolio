"""Wave 1472: case-study .tw scroll regions — visible keyboard focus ring."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
CSS = (REPO / "site/style.css").read_text(encoding="utf-8")


def test_focus_visible_ring_has_glow():
    assert ".tw:focus-visible{outline:2px solid var(--accent);outline-offset:2px;box-shadow:0 0 0 5px color-mix(in srgb,var(--accent) 30%,transparent)}" in CSS


def test_focus_fallback_for_no_focus_visible_browsers():
    assert ".tw:focus{outline:2px solid var(--accent);outline-offset:2px}" in CSS


def test_every_case_study_tw_is_keyboard_focusable_and_labelled():
    pages = list((REPO / "site/case-studies").glob("*.html"))
    assert pages
    total = 0
    for page in pages:
        for m in re.finditer(r'<div class="tw"[^>]*>', page.read_text(encoding="utf-8")):
            total += 1
            assert 'tabindex="0"' in m.group(0), (page.name, m.group(0))
            assert 'role="region"' in m.group(0), (page.name, m.group(0))
            assert 'aria-label="Scrollable data table:' in m.group(0), (page.name, m.group(0))
    assert total >= 10
