"""Wave 278: BLUF-structured exec summaries on CS 06 / CS 10 (numbers
taken only from each page's own citation text)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
LABELS = ("Bottom line:", "What:", "Evidence:", "So what:", "Boundary:", "Next:")
PAGES = {
    "golden-set-construction.html": ["45-case", "23 positive / 21 reject", "0.1611", "ArcFace cosine"],
    "meta-mcp-tool-discovery-firewall.html": ["23-server / 292-tool", "100% attack recall", "3.76 ms p95", "92.47%"],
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
