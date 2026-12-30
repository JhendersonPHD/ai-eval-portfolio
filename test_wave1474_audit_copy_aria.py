"""Wave 1474: audit.html copy feedback — aria-live announcements + fallback."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site/audit.html").read_text(encoding="utf-8")


def test_shared_copy_helper_with_fallback():
    assert "function copyWithFallback(txt, anchor, okMsg, failMsg)" in HTML
    assert "navigator.clipboard.writeText(txt)" in HTML
    assert "document.execCommand('copy')" in HTML  # no-clipboard fallback
    assert "setAttribute('aria-live','polite')" in HTML
    assert "setAttribute('role','status')" in HTML


def test_code_path_click_announces_copied_path():
    assert "copyWithFallback(c.textContent.trim(), c, 'Copied path: '" in HTML
    assert "'Copy failed — select the path and copy manually.'" in HTML


def test_existing_statuses_name_what_was_copied():
    for msg in ("Copied 2-line citation.", "Copied scope summary to clipboard.",
                "Copied 4-line approval memo."):
        assert msg in HTML


def test_no_air_gap_leaks():
    assert "GlassThorn" not in HTML
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", HTML)
