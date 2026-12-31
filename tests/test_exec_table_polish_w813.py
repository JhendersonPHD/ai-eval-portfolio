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

def test_exec_summary_pages_invariants():
    # W813 pinned a literal count (13 at the time); W843/W840 later added
    # architecture, videos and proof-matrix sections and the suite went red
    # with no regression (W393 found the same rot in w1364). A frozen 16-name
    # list would rot the same way, so pin invariants instead: pages exist,
    # the flagship set is covered, no case study is summary-less, none has
    # duplicates.
    found = set()
    for f in sorted(glob.glob(str(SITE / "*.html"))):
        t = open(f, encoding="utf-8", errors="ignore").read()
        n = len(re.findall(r'<section[^>]*class="exec-summary"', t))
        assert n <= 1, (Path(f).name, n, "duplicate exec-summary sections")
        if n:
            found.add(Path(f).name)
    assert found, "no exec-summary sections site-wide"
    for name in ("grounding-pareto-frontier.html", "live-search-eval-explainer.html",
                 "dom-action-replay-validator.html", "citation-entailment-pareto.html",
                 "index.html", "videos.html", "architecture.html", "proof-matrix.html"):
        assert name in found, name
    missing = []
    for f in sorted(glob.glob(str(SITE / "case-studies" / "*.html"))):
        t = open(f, encoding="utf-8", errors="ignore").read()
        if "<h1" in t and not re.search(r'class="exec-summary"', t):
            missing.append(Path(f).name)
    assert missing == [], missing

