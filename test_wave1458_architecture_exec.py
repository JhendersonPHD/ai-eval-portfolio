"""Wave 1458: architecture.html exec-summary canonicalisation.

Page already had an exec-summary and wrapped tables; the gaps were
structural: "In 30 seconds" heading, an unlabelled paragraph, and
What+Evidence / So what+Boundary merged into single <p> elements.
Now: six labels, one <p> each, in order, Bottom line <=35 words.
Tables: exactly one scroll ancestor (.tw or .ar-scroll) each, never
a nested double .tw (d3c477ab law).
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site" / "architecture.html").read_text(encoding="utf-8")

LABELS = ("Bottom line:", "What:", "Evidence:", "Boundary:", "So what:", "Next:")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
TOKEN_RE = re.compile(
    r"<!--.*?-->|<(/?)([a-zA-Z][a-zA-Z0-9-]*)((?:[^>\"']|\"[^\"]*\"|'[^']*')*?)(/?)>",
    re.S)


def _exec_block() -> str:
    i = HTML.index('<section class="exec-summary"')
    return HTML[i:HTML.index("</section>", i)]


def _table_scroll_ancestors() -> list[list[str]]:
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


def test_exec_heading_and_six_labels_one_paragraph_each_in_order():
    blk = _exec_block()
    assert "<h2 id=\"exec\">In 15 seconds</h2>" in blk
    assert 'aria-labelledby="exec"' in blk
    paras = re.findall(r"<p>(.*?)</p>", blk, re.S)
    assert len(paras) == 6, paras
    for para, label in zip(paras, LABELS):
        assert para.startswith(f"<strong>{label}</strong>"), (label, para[:60])
    assert "In one sentence:" not in blk


def test_bottom_line_at_most_35_words_and_next_resolves():
    blk = _exec_block()
    m = re.search(r"<strong>Bottom line:</strong>(.*?)</p>", blk, re.S)
    assert m and len(re.findall(r"\S+", re.sub(r"<[^>]+>", " ", m.group(1)))) <= 35
    assert 'href="#arch-master"' in blk
    assert 'id="arch-master"' in HTML


def test_every_table_exactly_one_scroll_ancestor_no_nested_tw():
    ancestors = _table_scroll_ancestors()
    assert len(ancestors) == 3, ancestors
    for cls_list in ancestors:
        scroll = [c for c in cls_list if "tw" in c.split() or "ar-scroll" in c.split()]
        assert len(scroll) == 1, cls_list
        assert sum("tw" in c.split() for c in cls_list) <= 1, cls_list
