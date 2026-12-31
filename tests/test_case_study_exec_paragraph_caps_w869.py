"""W869: exec-summary paragraph caps + pinned-column opacity.

The 15-second read stays scannable only if What:/Evidence: paragraphs
stay short (measured max 32 words / 4 sentences across the 6 case
studies). The mobile pinned first column must be fully opaque so
scrolled numbers never ghost through the row label.
"""
import html, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS_DIR = ROOT / "site" / "case-studies"
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _exec_paras(page):
    m = re.search(r'<section class="exec-summary".*?</section>',
                  page.read_text(encoding="utf-8"), re.S)
    assert m, page.name
    return [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", p)).split())
            for p in re.findall(r"<p>(.*?)</p>", m.group(0), re.S)]


def test_exec_paragraphs_stay_short():
    for page in sorted(CS_DIR.glob("*.html")):
        paras = _exec_paras(page)
        assert len(paras) >= 2, page.name
        # W934: shipped form opens with an optional "Bottom line:" hook
        # (W873 pins it); What:/Evidence: are the next two paragraphs.
        body = paras[1:] if paras and paras[0].startswith("Bottom line:") else paras
        assert "What:" in body[0] and "Evidence:" in body[1], page.name
        for para in body[:2]:
            assert len(para.split()) <= 35, f"{page.name}: {len(para.split())} words"
            assert para.count(". ") + 1 <= 4, f"{page.name}: too many sentences"


def test_pinned_first_column_is_fully_opaque():
    m = re.search(r"\.tw tbody th\{([^}]*)\}", CSS)
    assert m, ".tw tbody th rule missing"
    assert "background:var(--panel2)" in m.group(1), m.group(1)
    assert "color-mix" not in m.group(1), m.group(1)
