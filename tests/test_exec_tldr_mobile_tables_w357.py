"""Wave 357 — plain-language TL;DR lead + mobile table scroll.

Index and recruiter-pack get a one-sentence plain-language lead before the
dense pm-exec-banner (numbers already on the page, air-gap clean). Every
table in oss-tools-hub.html must sit inside a scrollable wrapper
(.ocm-wrap / .tw / .rifpm-wrap) so it scrolls on mobile instead of
overflowing the viewport.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRAPPERS = {"ocm-wrap", "tw", "rifpm-wrap", "ar-scroll", "ck-table-wrap",
            "bro-table-scroll", "alm-table-wrap"}


def _read(name):
    return (ROOT / "site" / name).read_text(encoding="utf-8")


def _tldr(html):
    m = re.search(r'<p class="exec-tldr">(.*?)</p>', html, re.S)
    assert m, "no exec-tldr lead"
    return re.sub(r"<[^>]+>", "", m.group(1)).strip()


def test_tldr_present_short_and_before_banner():
    for page in ("index.html", "recruiter-pack.html"):
        html = _read(page)
        assert html.index('class="exec-tldr"') < html.index('class="pm-exec-banner"'), page
        text = _tldr(html)
        assert text.startswith("In one sentence:"), page
        assert len(text.split()) <= 30, f"{page}: TL;DR {len(text.split())} words > 30"
        assert "36" in text and "36" in html, page  # number already on the page
        for banned in ("ZWork", "Probate", "koopa"):
            assert banned not in text, page


class _TableStack(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.bare = [], 0

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class", "")
        if tag == "table":
            if not any(c in WRAPPERS for c in self.stack):
                self.bare += 1
        self.stack.append(cls)

    def handle_endtag(self, tag):
        if self.stack:
            self.stack.pop()


def test_every_oss_tools_hub_table_is_wrapped():
    parser = _TableStack()
    parser.feed(_read("oss-tools-hub.html"))
    assert parser.bare == 0, f"{parser.bare} tables outside a scroll wrapper"
