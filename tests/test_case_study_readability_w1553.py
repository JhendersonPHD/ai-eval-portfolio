"""Wave 1553: case-study structure guards — exec first, headers scoped,
captions substantive, .tw aria-labels prefixed.

Audit at W1553 found all 6 pages already satisfy these; pin them so a
future edit cannot push the verdict block below a table, drop a scope,
or shrink a caption to a stub.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "site" / "case-studies"


def _pages():
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == 6
    return pages


def test_exec_summary_precedes_first_table():
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        assert text.find('id="exec-summary"') < text.find("<table"), page.name


def test_every_header_cell_scoped():
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        ths = re.findall(r"<th\b[^>]*>", text)
        assert ths, page.name
        assert all("scope=" in h for h in ths), page.name


def test_captions_substantive_and_tw_aria_prefixed():
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        captions = [re.sub(r"<[^>]+>", "", c).strip()
                    for c in re.findall(r"<caption[^>]*>(.*?)</caption>", text, re.S)]
        assert captions and all(len(c) >= 40 for c in captions), page.name
        for m in re.finditer(r'<div class="tw"[^>]*>', text):
            label = re.search(r'aria-label="([^"]+)"', m.group(0))
            assert label and label.group(1).startswith("Scrollable data table: "), (
                page.name, m.group(0))
