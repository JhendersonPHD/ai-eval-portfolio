"""W900: every <section class="exec-summary"> site-wide (recursive,
incl. site/case-studies/) is named by its heading via
aria-labelledby="exec" + <h2 id="exec"> (W3C ARIA13). W883 fixed the
5 top-level pages; the 6 case-study pages still used aria-label."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SECTION_RE = re.compile(r'<section[^>]*class="[^"]*exec-summary[^"]*"[^>]*>', re.S)


def _exec_sections(page: Path):
    text = page.read_text(encoding="utf-8", errors="ignore")
    for m in SECTION_RE.finditer(text):
        after = text[m.end():m.end() + 400]
        h2 = re.search(r"<h2[^>]*>", after)
        yield m.group(0), (h2.group(0) if h2 else None)


def test_all_exec_sections_labelledby_heading():
    bad = []
    for page in sorted(SITE.rglob("*.html")):
        for section, h2 in _exec_sections(page):
            if 'aria-labelledby="exec"' not in section or not h2 or 'id="exec"' not in h2:
                bad.append((str(page.relative_to(SITE)), section[:100], h2))
    assert not bad, bad


def test_case_study_exec_sections_fixed():
    pages = sorted((SITE / "case-studies").glob("*.html"))
    checked = 0
    for page in pages:
        for section, h2 in _exec_sections(page):
            checked += 1
            assert 'aria-labelledby="exec"' in section, page
            assert h2 and 'id="exec"' in h2, page
    assert checked >= 6, checked
