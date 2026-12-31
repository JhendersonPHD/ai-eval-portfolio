"""W887: every exec-summary Next paragraph is actionable (link or command), and its anchor resolves."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_next_paragraph_actionable_and_anchor_resolves():
    checked = 0
    for page in sorted(SITE.glob("*.html")):
        html = page.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'<section class="exec-summary"[^>]*>(.*?)</section>', html, re.S):
            nxt = re.search(r'<strong>Next:</strong>(.*?)</p>', m.group(1), re.S)
            assert nxt, page.name
            checked += 1
            assert "<a " in nxt.group(1) or "<code" in nxt.group(1), (page.name, nxt.group(1)[:100])
            for href in re.findall(r'href="#([^"]+)"', nxt.group(1)):
                assert f'id="{href}"' in html, (page.name, href)
    assert checked >= 20, checked
