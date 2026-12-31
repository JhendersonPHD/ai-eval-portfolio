"""Wave 1485: app.js copy-command fallback + ARIA live announcement."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
JS = (REPO / "site/app.js").read_text(encoding="utf-8")


def test_announces_only_after_clipboard_resolves():
    assert "navigator.clipboard.writeText(cmd).then(function(){" in JS
    assert "announce('Copied '+lbl+'.');" in JS
    # no optimistic pre-promise announcement left in the handler
    assert "auditStatus.textContent='Copied '+lbl+'.';" not in JS


def test_legacy_fallback_and_distinct_failure_messages():
    assert "document.execCommand('copy')" in JS
    assert "Copy failed" in JS and "select the command and copy manually" in JS
    assert "Copy unavailable" in JS  # no navigator.clipboard at all


def test_status_forced_to_polite_atomic_live_region():
    assert "auditStatus.setAttribute('aria-live','polite')" in JS
    assert "auditStatus.setAttribute('aria-atomic','true')" in JS


def test_no_air_gap_leaks():
    assert "GlassThorn" not in JS
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", JS)
