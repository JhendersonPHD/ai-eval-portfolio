"""Wave 1454: h3-clip-showcase exec-summary + single-wrapper .tw guard.

Page is hand-maintained (no builder). Exec-summary leads with Bottom line
(<=35 words, per W1451 fix) before the filter controls, carries all six
labels in order, and its Next link resolves. .tw CSS provides the mobile
scrollport law; every <table> (none today) must sit in exactly one .tw
ancestor so a future table cannot regress to a nested double wrapper.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site" / "h3-clip-showcase.html").read_text(encoding="utf-8")
CSS = (REPO / "site" / "h3-clip-showcase.css").read_text(encoding="utf-8")

LABELS = ("Bottom line:", "What:", "Evidence:", "Boundary:", "So what:", "Next:")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
TOKEN_RE = re.compile(
    r"<!--.*?-->|<(/?)([a-zA-Z][a-zA-Z0-9-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*?)(/?)>",
    re.S)


def _table_tw_counts() -> list[int]:
    """Count .tw ancestors for each <table>, via an open-tag stack."""
    stack: list[tuple[str, str]] = []
    out: list[int] = []
    for m in TOKEN_RE.finditer(HTML):
        if m.group(2) is None:
            continue
        tag, closing, attrs, selfclose = (
            m.group(2).lower(), m.group(1), m.group(3) or "", m.group(4))
        if closing:
            if stack and stack[-1][0] == tag:
                stack.pop()
            continue
        if tag == "table":
            out.append(sum("tw" in cls.split() for _, cls in stack))
        if tag not in VOID and not selfclose:
            cls = re.search(r'class="([^"]*)"', attrs)
            stack.append((tag, cls.group(1) if cls else ""))
    return out


def test_exec_summary_leads_before_controls():
    assert 'id="exec-summary"' in HTML
    assert HTML.index('id="exec-summary"') < HTML.index('class="hs-controls"')
    assert HTML.index("<strong>Bottom line:</strong>") < HTML.index("<strong>What:</strong>")


def test_exec_summary_six_labels_in_order_and_next_resolves():
    positions = [HTML.index(f"<strong>{label}</strong>") for label in LABELS]
    assert positions == sorted(positions), LABELS
    assert 'id="exec"' in HTML and 'aria-labelledby="exec"' in HTML
    assert (REPO / "site" / "h3-social-gallery.html").is_file()
    assert 'href="h3-social-gallery.html"' in HTML


def test_bottom_line_at_most_35_words():
    m = re.search(r"<strong>Bottom line:</strong>(.*?)</p>", HTML, re.S)
    assert m, "Bottom line paragraph missing"
    words = re.findall(r"\S+", re.sub(r"<[^>]+>", " ", m.group(1)))
    assert len(words) <= 35, len(words)


def test_tw_css_mobile_scroll_law():
    assert re.search(r"\.tw\{[^}]*overflow-x:auto", CSS)
    assert ".tw:focus-visible" in CSS
    assert re.search(r"\.tw thead th\{[^}]*position:sticky", CSS)


def test_no_table_outside_exactly_one_tw():
    counts = _table_tw_counts()
    assert all(c == 1 for c in counts), counts  # vacuous until first table lands
