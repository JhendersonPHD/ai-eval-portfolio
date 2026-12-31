"""Wave 275: BLUF-structured exec summaries on CS 01 / CS 16 (numbers
taken only from each page's own citation text) + sticky header for
.ar-scroll tables on mobile scroll."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
LABELS = ("Bottom line:", "What:", "Evidence:", "So what:", "Boundary:", "Next:")
PAGES = {
    "eval-benchmark-reproducibility.html": ["100-example", "seed 42", "17 points"],
    "coordinate-ruler-perceptual-gate.html": ["44.2%", "98.3%", "120 UI targets", "96 post-click"],
}


def _exec_section(page: str) -> str:
    text = (SITE / page).read_text(encoding="utf-8", errors="ignore")
    m = re.search(r'<section class="exec-summary".*?</section>', text, re.S)
    assert m, page
    return m.group(0)


def test_exec_summaries_carry_six_bluf_labels():
    for page in PAGES:
        section = _exec_section(page)
        for label in LABELS:
            assert f"<strong>{label}</strong>" in section, (page, label)
        assert section.count("<h2") == 1 and 'id="exec"' in section, page


def test_exec_summary_numbers_match_page_citation():
    for page, numbers in PAGES.items():
        section = _exec_section(page)
        for number in numbers:
            assert number in section, (page, number)


def test_ar_scroll_thead_is_sticky():
    css = (SITE / "style.css").read_text(encoding="utf-8", errors="ignore")
    assert ".ar-scroll thead th{position:sticky;top:0" in css
