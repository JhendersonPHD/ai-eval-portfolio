"""W861: every case-study exec-summary Next: action links somewhere real.

W850 grounded exec numbers, W853 pinned Next:/Boundary: presence, W856
pinned readability. Presence alone lets a Next: point at a moved page.
This pins: each exec-summary has a Next: label, at least one link inside
it, every href resolves relative to site/case-studies/, and the link
text names its target (reproduction guide / proof matrix).
"""
import re
from pathlib import Path

CS_DIR = Path(__file__).resolve().parent.parent / "site" / "case-studies"
EXEC_RE = re.compile(r'<section class="exec-summary".*?</section>', re.S)
NEXT_RE = re.compile(r'Next:\s*(.*?)(?=\s*Boundary:|$)', re.S)


def _pages():
    pages = sorted(CS_DIR.glob("*.html"))
    assert pages, "no case-study pages"
    return pages


def test_exec_next_has_resolving_links():
    for page in _pages():
        m = EXEC_RE.search(page.read_text(encoding="utf-8"))
        assert m, f"{page.name}: exec-summary missing"
        nxt = NEXT_RE.search(m.group(0))
        assert nxt, f"{page.name}: Next: missing"
        hrefs = re.findall(r'href="([^"]+)"', nxt.group(1))
        assert hrefs, f"{page.name}: Next: has no link"
        for href in hrefs:
            assert (CS_DIR / href.split("#")[0]).is_file(), f"{page.name}: Next: link dead: {href}"


def test_exec_next_link_text_names_target():
    for page in _pages():
        m = EXEC_RE.search(page.read_text(encoding="utf-8"))
        nxt = NEXT_RE.search(m.group(0))
        for href, text in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>([^<]+)</a>', nxt.group(1)):
            assert text.strip(), f"{page.name}: empty link text for {href}"
            assert "guide" in text.lower() or "matrix" in text.lower(), \
                f"{page.name}: link text does not name target: {text!r} -> {href}"
