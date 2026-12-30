"""Wave 265 — every scroll wrapper is keyboard-focusable and named.

Lab pages use per-page `*-table-scroll` wrappers (not `.tw`); 60 of them
lacked tabindex/aria-label, so keyboard users could not scroll wide
tables. Also pins exec-summary first sentences <=35 words.
"""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def test_scroll_wrappers_focusable_and_named():
    bad = []
    for p in sorted(SITE.rglob("*.html")):
        t = p.read_text(errors="ignore")
        for m in re.finditer(r'<div\b[^>]*class="[^"]*scroll[^"]*"[^>]*>', t, re.I):
            if 'tabindex' not in m.group(0) or (
                'aria-label' not in m.group(0) and 'aria-labelledby' not in m.group(0)
            ):
                bad.append((str(p.relative_to(SITE)), m.group(0)[:120]))
    assert not bad, bad[:5]


def test_exec_summary_first_sentence_le_35_words():
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.stack = []
            self.execs = []

        def handle_starttag(self, tag, attrs):
            d = dict(attrs)
            if "exec-summary" in set(d.get("class", "").split()):
                self.execs.append([])
            self.stack.append((tag, d))

        def handle_endtag(self, tag):
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i][0] == tag:
                    del self.stack[i:]
                    break

        def handle_data(self, data):
            if self.execs and self.stack and "exec-summary" in set(
                self.stack[-1][1].get("class", "").split()
            ):
                self.execs[-1].append(data)

    long_first = []
    for p in sorted(SITE.rglob("*.html")):
        parser = P()
        try:
            parser.feed(p.read_text(errors="ignore"))
        except Exception:
            continue
        for e in parser.execs:
            txt = " ".join(e).strip()
            first = re.split(r"(?<=[.!?])\s", txt, maxsplit=1)[0]
            if len(first.split()) > 35:
                long_first.append((str(p.relative_to(SITE)), len(first.split())))
    assert not long_first, long_first[:5]
