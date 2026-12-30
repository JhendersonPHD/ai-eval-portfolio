"""W866: exec-summary structure + sticky-header opacity on case studies.

Exec summaries are the 15-second read: What: must precede Evidence: and
the whole section stays <=120 words. Mobile .tw tables keep a sticky
header row, which needs an opaque background or body rows show through
while scrolling (same fix .ocm-wrap/.rifpm-wrap already carry).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS_DIR = ROOT / "site" / "case-studies"
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _exec(html):
    m = re.search(r'<section class="exec-summary".*?</section>', html, re.S)
    assert m, "exec-summary missing"
    return m.group(0)


def test_exec_summary_what_precedes_evidence_and_stays_short():
    pages = sorted(CS_DIR.glob("*.html"))
    assert pages
    for page in pages:
        text = re.sub(r"<[^>]+>", " ", _exec(page.read_text(encoding="utf-8")))
        text = " ".join(text.split())
        assert text.index("What:") < text.index("Evidence:"), page.name
        assert len(text.split()) <= 120, f"{page.name}: {len(text.split())} words"
        assert "Next:" in text and "Boundary:" in text, page.name


def test_tw_sticky_header_is_opaque():
    m = re.search(r"\.tw thead th\{([^}]*)\}", CSS)
    assert m, ".tw thead th rule missing"
    assert "position:sticky" in m.group(1) and "background:" in m.group(1), m.group(1)


def test_all_tw_tables_have_sticky_header_context():
    # Every case-study table lives in a .tw wrapper whose header rule is
    # now opaque; no bare <table> outside a wrapper.
    for page in sorted(CS_DIR.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        assert html.count("<table") == html.count('class="tw"'), page.name
