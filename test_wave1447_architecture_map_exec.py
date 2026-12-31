"""Wave 1447: architecture-map exec-summary + .tw guard.

Page has no tables today, so .tw is a zero-table guard: every <table>
must be wrapped in exactly one .tw (vacuously true now; fails the day
a table lands unwrapped). Exec-summary must lead with Bottom line
before the lede, carry all six labels, generated counts, and a
resolving Next link.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = REPO / "site" / "architecture-map.html"
BUILDER = REPO / "scripts" / "build_architecture_map.py"


def _text() -> str:
    return HTML.read_text(encoding="utf-8")


def test_exec_summary_leads_with_bottom_line_before_lede():
    text = _text()
    assert 'id="exec-summary"' in text
    assert text.index('id="exec-summary"') < text.index('class="am-lede"')
    assert text.index("<strong>Bottom line:</strong>") < text.index("<strong>What:</strong>")


def test_exec_summary_has_all_six_labels_and_generated_counts():
    text = _text()
    for label in ("Bottom line:", "What:", "Evidence:", "Boundary:", "So what:", "Next:"):
        assert f"<strong>{label}</strong>" in text, label
    # Generated counts, not hand-maintained: 8 tools / 14 islands / 4 hooks.
    assert "8 MIT evaluation tools, 14 explorer islands, and 4 rendered 12s H3 hooks" in text
    assert 'id="exec"' in text and 'aria-labelledby="exec"' in text


def test_next_link_resolves():
    text = _text()
    assert (REPO / "site" / "oss-tools-hub.html").is_file()
    assert 'href="oss-tools-hub.html"' in text


def test_tw_guard_zero_tables_and_css_present():
    text = _text()
    assert text.count("<table") == text.count('class="tw"'), (
        "every <table> must be wrapped in exactly one .tw"
    )
    assert ".tw{overflow-x:auto" in text
    assert "min-height:44px" in text
    assert ".exec-summary{" in text
    # Builder is source of truth: same section present there.
    builder = BUILDER.read_text(encoding="utf-8")
    assert 'id="exec-summary"' in builder and ".tw{overflow-x:auto" in builder
