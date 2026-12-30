"""Wave 1468: reproduction guide — copy-button feedback on code blocks.

Every `pre > code` (except the .cite-pre fallback) gets a Copy button and
an aria-live status span; clipboard API with execCommand fallback.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site/eval-reproduction-guide.html").read_text(encoding="utf-8")


def test_enhancer_targets_pre_code_and_skips_cite_pre():
    assert "document.querySelectorAll('pre > code')" in HTML
    assert "pre.classList.contains('cite-pre')" in HTML


def test_copy_feedback_and_aria_live():
    assert "navigator.clipboard.writeText" in HTML
    assert "document.execCommand('copy')" in HTML  # fallback
    assert "setAttribute('aria-live','polite')" in HTML
    assert "setAttribute('role','status')" in HTML
    assert "'Copied ✓'" in HTML and "'Copied to clipboard'" in HTML
    assert "'Copy failed — select and copy manually'" in HTML
    assert "setTimeout" in HTML  # feedback reverts


def test_button_accessible_and_styled():
    assert "setAttribute('aria-label','Copy code block')" in HTML
    assert ".code-copy-btn" in HTML and ".code-copy-status" in HTML
    assert ".code-copy-wrap{position:relative}" in HTML


def test_no_air_gap_leaks():
    assert "GlassThorn" not in HTML
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", HTML)
