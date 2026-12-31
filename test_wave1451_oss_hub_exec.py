"""Wave 1451: oss-tools-hub exec-summary + table-scroll guard.

Hub is hand-maintained (no builder), so the guard is a static pin:
exec-summary leads with Bottom line before the first island section,
carries all six labels and a resolving Next link; every <table> sits
inside a scroll wrapper (.ocm-wrap, .rifpm-wrap, or .tw) so no table
overflows a phone viewport; .tw CSS is present for future tables.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site" / "oss-tools-hub.html").read_text(encoding="utf-8")

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
TOKEN_RE = re.compile(
    r"<!--.*?-->|<(/?)([a-zA-Z][a-zA-Z0-9-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*?)(/?)>",
    re.S)


def _table_ancestors() -> list[list[str]]:
    """Ancestor class strings for each <table>, via an open-tag stack."""
    stack: list[tuple[str, str]] = []
    out: list[list[str]] = []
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
            out.append([cls for _, cls in stack])
        if tag not in VOID and not selfclose:
            cls = re.search(r'class="([^"]*)"', attrs)
            stack.append((tag, cls.group(1) if cls else ""))
    return out


def test_exec_summary_leads_with_bottom_line():
    assert 'id="exec-summary"' in HTML
    assert HTML.index('id="exec-summary"') < HTML.index('class="hk12"')
    assert HTML.index("<strong>Bottom line:</strong>") < HTML.index("<strong>What:</strong>")


def test_exec_summary_has_all_six_labels_and_resolving_next():
    for label in ("Bottom line:", "What:", "Evidence:", "Boundary:", "So what:", "Next:"):
        assert f"<strong>{label}</strong>" in HTML, label
    assert 'id="exec"' in HTML and 'aria-labelledby="exec"' in HTML
    assert (REPO / "site" / "architecture-map.html").is_file()
    assert 'href="architecture-map.html"' in HTML


def test_every_table_inside_a_scroll_wrapper():
    ancestors = _table_ancestors()
    assert len(ancestors) == 9, f"expected 9 tables, found {len(ancestors)}"
    for anc in ancestors:
        assert any("ocm-wrap" in c or "rifpm-wrap" in c or 'class="tw"' in c or c == "tw"
                   for c in anc), f"table without scroll wrapper: {anc}"


def test_tw_css_present_for_future_tables():
    assert ".tw{overflow-x:auto" in HTML
    assert ".exec-summary{" in HTML
