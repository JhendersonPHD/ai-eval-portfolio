"""Wave 242 — every scroll-wrapped table carries a <caption>.

Wrapped tables previously relied on the wrapper's aria-label alone; a
caption gives the table its own name in the outline and on mobile, where
the wrapper label is easy to miss. Caption text comes from the nearest
preceding heading.
"""
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))

WRAP = {"tw", "oc-wrap", "ck-table-wrap", "ocm-wrap", "rifpm-wrap",
        "bro-table-scroll", "table-wrap", "scroll-wrap"}


class _Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.in_table = False
        self.has_cap = False
        self.bad = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("div", "section"):
            self.stack.append(bool(WRAP & set(d.get("class", "").split())))
        if tag == "table":
            self.in_table = True
            self.has_cap = False
            self.wrapped = any(self.stack)
        if tag == "caption" and self.in_table:
            self.has_cap = True

    def handle_endtag(self, tag):
        if tag in ("div", "section") and self.stack:
            self.stack.pop()
        if tag == "table" and self.in_table:
            if self.wrapped and not self.has_cap:
                self.bad += 1
            self.in_table = False


def test_all_scroll_wrapped_tables_have_caption():
    bad = []
    for p in PAGES:
        parser = _Audit()
        parser.feed(p.read_text(encoding="utf-8", errors="ignore"))
        if parser.bad:
            bad.append((p.name, parser.bad))
    assert not bad, bad
