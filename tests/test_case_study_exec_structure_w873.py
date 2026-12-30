"""W873: exec-summary structure + mobile table identity lock.

Every case study must keep What/Evidence/Boundary/Next in order, with
Next links resolving to real site pages, and every .tw table must use
<th scope="row"> first cells so the <=640px sticky first column pins a
label (not a data cell) while numbers scroll.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS_DIR = ROOT / "site" / "case-studies"
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
LABELS = ("What:", "Evidence:", "Boundary:", "Next:")


def _exec(page):
    m = re.search(r'<section class="exec-summary".*?</section>',
                  page.read_text(encoding="utf-8"), re.S)
    assert m, page.name
    return m.group(0)


def test_exec_summary_four_part_structure():
    for page in sorted(CS_DIR.glob("*.html")):
        seg = _exec(page)
        assert "<h2>In 15 seconds</h2>" in seg, page.name
        paras = re.findall(r"<p>(.*?)</p>", seg, re.S)
        assert len(paras) == 4, (page.name, len(paras))
        for para, label in zip(paras, LABELS):
            assert f"<strong>{label}</strong>" in para, (page.name, label)


def test_next_links_resolve_to_site_pages():
    for page in sorted(CS_DIR.glob("*.html")):
        seg = _exec(page)
        next_para = re.findall(r"<p>(.*?)</p>", seg, re.S)[3]
        hrefs = re.findall(r'href="([^"]+)"', next_para)
        assert len(hrefs) >= 2, (page.name, hrefs)
        for href in hrefs:
            assert not href.startswith(("http", "#")), (page.name, href)
            assert (page.parent / href).is_file(), (page.name, href)


def test_tw_first_cells_are_row_headers():
    for page in sorted(CS_DIR.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        for body in re.findall(r"<tbody>(.*?)</tbody>", text, re.S):
            for row in re.findall(r"<tr>(.*?)</tr>", body, re.S):
                first = re.match(r"\s*<(th|td)", row)
                assert first and first.group(1) == "th", page.name
                assert 'scope="row"' in row[:200], page.name


def test_sticky_first_column_rule_present():
    assert ".tw tbody th{position:sticky;left:0" in CSS
    assert ".tw thead th:first-child{left:0" in CSS
