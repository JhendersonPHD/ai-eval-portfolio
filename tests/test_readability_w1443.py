"""Wave 1443: case-study exec summaries lead with Bottom line; every table
uses exactly one single `.tw` scroll wrapper (never nested double `.tw`)."""
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted((ROOT / "site" / "case-studies").glob("*.html"))
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
LABELS = ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]


class _TwParser(HTMLParser):
    """Track .tw nesting and tables per wrapper via a real tag stack."""

    def __init__(self):
        super().__init__()
        self.stack = []
        self.tw_tables = []  # table count per closed .tw
        self._open = []  # [stack depth at open, table count]
        self.max_open = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "div" and "tw" in d.get("class", "").split():
            self._open.append([len(self.stack), 0])
            self.max_open = max(self.max_open, len(self._open))
        if tag == "table" and self._open:
            self._open[-1][1] += 1
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "div" and self._open and len(self.stack) == self._open[-1][0] + 1:
            self.tw_tables.append(self._open.pop()[1])
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.stack.pop()
            self.stack.pop()


def _exec(page: Path) -> str:
    m = re.search(r'<section class="exec-summary".*?</section>',
                  page.read_text(encoding="utf-8"), re.S)
    assert m, f"{page.name}: no exec-summary"
    return m.group(0)


def test_case_studies_exist():
    assert len(PAGES) == 6, [p.name for p in PAGES]


def test_exec_bottom_line_first_in_order_and_budget():
    for page in PAGES:
        block = _exec(page)
        idx = [block.find(f"<strong>{k}:</strong>") for k in LABELS]
        assert all(i >= 0 for i in idx), (page.name, idx)
        assert idx == sorted(idx), (page.name, idx)
        assert block.count("<strong>Bottom line:</strong>") == 1, page.name
        after_h2 = block.split("</h2>", 1)[1]
        assert after_h2.lstrip().startswith(
            "<p><strong>Bottom line:</strong>"), (page.name, after_h2[:80])
        assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300, page.name


def test_exec_bottom_line_reuses_evidence_facts_and_air_gap():
    for page in PAGES:
        block = _exec(page)
        bottom = re.search(r"<strong>Bottom line:</strong>(.*?)</p>", block, re.S).group(1)
        evidence = re.search(r"<strong>Evidence:</strong>(.*?)</p>", block, re.S).group(1)
        assert re.search(r"\d", bottom), page.name
        assert any(tok in evidence for tok in re.findall(r"\d[\d,.]*", bottom)), page.name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block), page.name
        for leak in ("ZWork", "Probate", "GlassThorn"):
            assert leak not in block, (page.name, leak)


def test_single_tw_wrapper_per_table_never_nested():
    for page in PAGES:
        parser = _TwParser()
        text = page.read_text(encoding="utf-8")
        parser.feed(text)
        assert parser.max_open == 1, (page.name, parser.max_open)
        assert parser.tw_tables, page.name
        assert all(n == 1 for n in parser.tw_tables), (page.name, parser.tw_tables)
        assert len(parser.tw_tables) == text.count("<table"), page.name


def test_tw_and_exec_css_present():
    assert ".tw{overflow-x:auto" in CSS
    assert ".exec-summary{" in CSS
    assert ".tw:focus-visible" in CSS
