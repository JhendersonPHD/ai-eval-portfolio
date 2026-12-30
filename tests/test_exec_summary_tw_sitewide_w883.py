"""W883: every exec-summary is labelledby its h2, 4 parts in order; every .tw is a labelled region."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_every_exec_summary_labelled_and_ordered():
    checked = 0
    for page in sorted(SITE.glob("*.html")):
        html = page.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'<section class="exec-summary"[^>]*>(.*?)</section>', html, re.S):
            checked += 1
            tag = m.group(0)[:200]
            assert 'aria-labelledby="exec"' in tag, page.name
            assert re.search(r'<h2[^>]*id="exec"[^>]*>', m.group(1)), page.name
            positions = [m.group(1).index(f"<strong>{k}:</strong>") for k in ("What", "Evidence", "Boundary", "Next")]
            assert positions == sorted(positions), page.name
    assert checked >= 20, checked


def test_every_tw_is_labelled_focusable_region():
    total = 0
    for page in sorted(SITE.glob("*.html")):
        html = page.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'<div[^>]*class="[^"]*\btw\b[^>]*>', html):
            total += 1
            assert 'tabindex="0"' in m.group(0) and 'role="region"' in m.group(0) and "aria-label" in m.group(0), (page.name, m.group(0))
    assert total >= 200, total
