"""Wave 1466: CS 21 above-the-fold baseline-vs-measured metric callout.

A .kv-callout strip sits directly after the exec-summary (before the
video explainer) with three baseline -> measured cards, all values
already pinned by the page's noscript/KPI blocks.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site/case-studies/unified-kv-vulkan-inference-recovery.html").read_text(encoding="utf-8")


def test_callout_sits_between_exec_summary_and_video():
    assert HTML.index('class="kv-callout"') > HTML.index('class="exec-summary"')
    assert HTML.index('class="kv-callout"') < HTML.index('class="video-explainer"')


def test_three_baseline_cards_with_exact_values():
    sec = HTML[HTML.index('class="kv-callout"'):HTML.index('class="video-explainer"')]
    assert sec.count("kv-callout-card") == 3
    assert "24,576 &rarr; 196,608 tokens (8&times;)" in sec
    assert "3,072-token wall &rarr; shared pool" in sec
    assert "24,576 / 8 = 3,072 per slot under Split-KV" in sec
    assert "40.78 tok/s at +0.00 GiB" in sec
    assert "18.69 GiB constant" in sec
    assert "$0.00 / 100 runs" in sec
    assert "baseline &rarr; measured" in sec


def test_callout_css_defined():
    assert ".kv-callout{display:grid" in HTML
    assert ".kv-callout .kv-callout-card" in HTML


def test_no_air_gap_leaks():
    assert "GlassThorn" not in HTML
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", HTML)
