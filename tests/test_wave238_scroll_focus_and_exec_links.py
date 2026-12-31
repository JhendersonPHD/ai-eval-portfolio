"""Wave 238 — mobile table scroll is keyboard-reachable; exec summaries link out.

48 scroll wrappers across 12 lab pages had overflow-x but no tabindex, so
keyboard users could not scroll wide tables on mobile. Every named scroll
wrapper site-wide must now carry tabindex="0". Exec summaries (W232 budget +
Next) must also carry at least one outbound link, so a recruiter can go
deeper without hunting.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))

WRAP = re.compile(r"\b(tw|oc-wrap|ck-table-wrap|ocm-wrap|rifpm-wrap|bro-table-scroll|table-wrap|scroll-wrap)\b")


def test_all_scroll_wrappers_are_keyboard_focusable():
    bad = []
    for p in PAGES:
        text = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"<(div|section)\b([^>]*)>", text):
            cls = re.search(r'class="([^"]*)"', m.group(2))
            if cls and WRAP.search(cls.group(1)) and 'tabindex="0"' not in m.group(2):
                bad.append((p.name, cls.group(1)[:60]))
    assert not bad, bad


class _Exec(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cur = None
        self.depth = 0
        self.sections = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if self.cur is None and tag in ("section", "div") and "exec" in d.get("class", "").lower():
            self.cur = {"links": 0}
            self.depth = 1
            return
        if self.cur is not None:
            self.depth += 1
            if tag == "a":
                self.cur["links"] += 1

    def handle_endtag(self, tag):
        if self.cur is not None:
            self.depth -= 1
            if self.depth == 0:
                self.sections.append(self.cur)
                self.cur = None


def test_all_exec_summaries_have_a_link():
    bad = []
    for p in PAGES:
        parser = _Exec()
        parser.feed(p.read_text(encoding="utf-8", errors="ignore"))
        for s in parser.sections:
            if s["links"] < 1:
                bad.append(p.name)
    assert not bad, bad
