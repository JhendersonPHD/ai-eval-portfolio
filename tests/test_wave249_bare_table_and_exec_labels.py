"""Wave 249 — bare-table mobile scroll + exec-summary label resolution.

Every page with a bare (unwrapped) table must load a stylesheet (or inline
<style>) carrying the <=640px `main table:not(...)` scroll rule with a
sticky thead, and every exec-summary aria-labelledby="exec" must resolve
to an id="exec" heading on the same page.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))
WRAP = {"tw", "oc-wrap", "ck-table-wrap", "ocm-wrap", "rifpm-wrap",
        "bro-table-scroll", "table-wrap", "scroll-wrap", "ar-scroll"}


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.bare = 0

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        self.stack.append((tag, d))
        if tag == "table" and not any(
            WRAP & set(d.get("class", "").split()) for _, d in self.stack[:-1]
        ):
            self.bare += 1

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()


def test_bare_table_pages_load_mobile_scroll_rule():
    bad = []
    for p in PAGES:
        text = p.read_text(encoding="utf-8", errors="ignore")
        parser = _Tables()
        parser.feed(text)
        if not parser.bare:
            continue
        sources = [m.group(1) for m in re.finditer(
            r"<style[^>]*>(.*?)</style>", text, re.S)]
        for rel in re.findall(r'href="([^"]+\.css)"', text):
            if rel.startswith("http"):
                continue
            css_path = p.parent / rel
            if css_path.is_file():
                sources.append(css_path.read_text(encoding="utf-8", errors="ignore"))
        if not any("main table:not" in s and "thead th{position:sticky" in s
                  for s in sources):
            bad.append(p.name)
    assert not bad, bad


def test_exec_summary_labels_resolve():
    bad = []
    for p in PAGES:
        text = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'<section[^>]*exec-summary[^>]*>', text):
            tag = m.group(0)
            if 'aria-labelledby="exec"' in tag and 'id="exec"' not in text:
                bad.append((p.name, "missing id=exec"))
            if "aria-label" not in tag and "aria-labelledby" not in tag:
                bad.append((p.name, "unlabelled"))
    assert not bad, bad
