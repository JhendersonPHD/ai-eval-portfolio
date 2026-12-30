"""Wave 268 — every table's direct-parent wrap/scroll div has overflow-x:auto.

Audit found exactly one gap: .ar-trace-scroll (architecture.html) was
overflow-y only, so wide trace tables could not scroll horizontally.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


class _P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.wraps = set()

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "table" and self.stack:
            for c in self.stack[-1][1].get("class", "").split():
                if "wrap" in c or "scroll" in c:
                    self.wraps.add(c)
        self.stack.append((tag, d))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def _css_for(page: Path, text: str) -> str:
    css = " ".join(re.findall(r"<style[^>]*>(.*?)</style>", text, re.S | re.I))
    for href in re.findall(r'<link[^>]*href="([^"]+\.css[^"]*)"', text):
        fp = (page.parent / href.split("?")[0]).resolve()
        if fp.exists():
            css += "\n" + fp.read_text(errors="ignore")
    return css


def test_direct_parent_wraps_have_overflow_x_auto():
    missing = []
    for p in sorted(SITE.rglob("*.html")):
        parser = _P()
        try:
            parser.feed(p.read_text(errors="ignore"))
        except Exception:
            continue
        if not parser.wraps:
            continue
        css = _css_for(p, p.read_text(errors="ignore"))
        for w in sorted(parser.wraps):
            if not re.search(r"\." + re.escape(w) + r"\b[^{]*\{[^}]*overflow-x\s*:\s*auto", css):
                missing.append((str(p.relative_to(SITE)), w))
    assert not missing, missing[:5]


def test_ar_trace_scroll_has_overflow_x():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    m = re.search(r"\.ar-trace-scroll\{([^}]*)\}", css)
    assert m and "overflow-x:auto" in m.group(1), m.group(1) if m else None
