"""Wave 245 — exec-summary lead clarity + mobile .tw table scroll.

Every .tw scroll wrapper must be keyboard-focusable and named (tabindex=0
+ aria-label/labelledby), every exec-summary lead paragraph <=120 words,
and style.css must keep .tw overflow-x, sticky thead, and the <=640px
480px floor so wide tables scroll instead of widening the page.
"""
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "site").glob("*.html")) + sorted(
    (ROOT / "site" / "case-studies").glob("*.html"))


class _Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.bad_tw = 0
        self.lead_words = 0
        self._cap = False
        self._depth = 0
        self._in_p = False
        self._buf = []
        self._lead_seen = False

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("div", "section") and "tw" in d.get("class", "").split():
            if d.get("tabindex") != "0" or not (
                d.get("aria-label") or d.get("aria-labelledby")
            ):
                self.bad_tw += 1
        if tag == "div" and "exec-summary" in d.get("class", "").split():
            self._cap = True
            self._depth = 1
        elif self._cap:
            if tag == "div":
                self._depth += 1
            if tag == "p" and not self._lead_seen:
                self._in_p = True
                self._buf = []

    def handle_endtag(self, tag):
        if self._cap and tag == "p" and self._in_p:
            self._in_p = False
            self._lead_seen = True
            self.lead_words = len(" ".join(self._buf).split())
        if self._cap and tag == "div":
            self._depth -= 1
            if self._depth == 0:
                self._cap = False

    def handle_data(self, data):
        if self._in_p:
            self._buf.append(data)


def test_all_tw_wrappers_focusable_and_named():
    bad = []
    for p in PAGES:
        a = _Audit()
        a.feed(p.read_text(encoding="utf-8", errors="ignore"))
        if a.bad_tw:
            bad.append((p.name, a.bad_tw))
    assert not bad, bad


def test_exec_summary_leads_at_most_120_words():
    bad = []
    for p in PAGES:
        a = _Audit()
        a.feed(p.read_text(encoding="utf-8", errors="ignore"))
        if a.lead_words > 120:
            bad.append((p.name, a.lead_words))
    assert not bad, bad


def test_tw_mobile_scroll_css():
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    assert ".tw{overflow-x:auto" in css
    assert ".tw thead th{position:sticky" in css
    assert ".tw table{min-width:min(480px,100%)}" in css  # W404 clamp
