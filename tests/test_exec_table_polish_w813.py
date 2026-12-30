"""W813: site-wide bare-table sweep + inline-style .tw parity (extends W811)."""
import glob, re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
VOID = {"br", "img", "hr", "input", "meta", "link", "source", "col", "wbr"}

class Bare(HTMLParser):
    def __init__(self):
        super().__init__(); self.stack = []; self.bare = 0
    def handle_starttag(self, tag, attrs):
        if tag == "table" and not any(s == "div" for s, _ in self.stack): self.bare += 1
        if tag not in VOID: self.stack.append((tag, dict(attrs)))
    def handle_startendtag(self, tag, attrs): pass
    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag: del self.stack[i:]; break

def test_no_bare_tables_site_wide():
    offenders = []
    for f in sorted(glob.glob(str(SITE / "*.html"))):
        p = Bare(); p.feed(open(f, encoding="utf-8", errors="ignore").read())
        if p.bare: offenders.append((Path(f).name, p.bare))
    assert offenders == [], offenders

def test_every_tw_focusable_site_wide():
    for f in sorted(glob.glob(str(SITE / "*.html"))):
        t = open(f, encoding="utf-8", errors="ignore").read()
        assert not re.search(r'<div class="tw">', t), Path(f).name

def test_inline_style_pages_carry_tw_rules():
    for name in ("grounding-pareto-frontier.html", "live-search-eval-explainer.html",
                 "dom-action-replay-validator.html"):
        t = (SITE / name).read_text(encoding="utf-8")
        assert ".tw{" in t and "overflow-x:auto" in t, name
        assert '<div class="tw" tabindex="0"' in t, name

def test_exec_summary_pages_unchanged_count():
    # 13 exec-summary sections: 10 case-study pages + index landing summary
    # + 3 inline-style pages (W817); exec-brief tool page is not a case
    # study and stays unclassed.
    n = 0
    for f in sorted(glob.glob(str(SITE / "*.html"))):
        t = open(f, encoding="utf-8", errors="ignore").read()
        if re.search(r'<section[^>]*class="exec-summary"', t): n += 1
    assert n == 13, n
