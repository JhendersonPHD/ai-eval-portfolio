"""Wave 206 — heading outline audit: one h1, no level skips, exec-summary first."""
import glob
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
        "site/audit.html", "site/architecture.html",
        "site/eval-reproduction-guide.html", "site/client-kit.html"]

class Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heads = []
        self._cur = None
    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "h3", "h4"):
            self._cur = tag
    def handle_endtag(self, tag):
        if tag == self._cur:
            self._cur = None
    def handle_data(self, data):
        if self._cur and data.strip():
            self.heads.append((self._cur, data.strip()))

def _parse(path):
    p = Headings()
    p.feed((ROOT / path).read_text(encoding="utf-8"))
    return p.heads

def test_core_pages_one_h1_no_level_skips():
    for path in CORE:
        heads = _parse(path)
        assert heads.count(("h1", heads[0][1])) == 1 or sum(1 for t, _ in heads if t == "h1") == 1, path
        prev = 0
        for tag, _ in heads:
            lvl = int(tag[1])
            assert lvl <= prev + 1, f"{path}: {tag} skips after h{prev}"
            prev = lvl

def test_case_study_pages_one_h1_no_level_skips():
    for path in sorted(glob.glob(str(ROOT / "site" / "case-studies" / "*.html"))):
        heads = _parse(Path(path).relative_to(ROOT).as_posix())
        assert sum(1 for t, _ in heads if t == "h1") == 1, path
        prev = 0
        for tag, _ in heads:
            lvl = int(tag[1])
            assert lvl <= prev + 1, f"{path}: {tag} skips after h{prev}"
            prev = lvl

def test_index_exec_summary_precedes_main_and_duplicate_is_cs21_pair():
    src = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    assert src.index('class="exec-summary"') < src.index("<main")
    heads = _parse("site/index.html")
    dups = [k for k, v in Counter(h for h in heads if h[0] in ("h2", "h3")).items() if v > 1]
    # Only known duplicate: CS 21 appears as both bento and grid card.
    assert dups == [("h3", "Unified-KV Vulkan Inference & Swap-Wedge Auto-Recovery")], dups
