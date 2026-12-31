"""Wave 1552: case-study exec-summary word budgets + long-table threshold.

W1549 pinned Bottom line <=25 words. This pins every move (What/Evidence/
Boundary/So what/Next) to <=35 words as a single <p> (measured max 34 at
W1552), Next links to existing files, and the .tw vertical-scroll rule:
tables with >=11 rows carry data-long-table (capped max-height), tables
with <=9 rows do not.
"""
import html
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "site" / "case-studies"
LABELS = ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]


def _pages():
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == 6
    return pages


def _exec(page):
    text = page.read_text(encoding="utf-8")
    blk = re.search(r'<section[^>]*class="exec-summary".*?</section>', text, re.S)
    assert blk, page.name
    return blk.group(0)


def test_every_move_single_paragraph_within_word_budget():
    for page in _pages():
        sec = _exec(page)
        moves = re.findall(r"<p><strong>([^<]+)</strong>(.*?)</p>", sec, re.S)
        assert [label for label, _ in moves] == [f"{l}:" for l in LABELS], page.name
        for label, body in moves:
            assert "<p>" not in body and "<ul" not in body, (page.name, label)
            words = html.unescape(re.sub(r"<[^>]+>", "", body)).split()
            assert 1 <= len(words) <= 35, (page.name, label, len(words))


def test_next_links_resolve_to_existing_files():
    for page in _pages():
        sec = _exec(page)
        nxt = re.search(r"<p><strong>Next:</strong>(.*?)</p>", sec, re.S).group(1)
        hrefs = re.findall(r'href="([^"]+)"', nxt)
        assert hrefs, page.name
        for href in hrefs:
            target = os.path.normpath(
                os.path.join(str(page.parent), href.split("#")[0]))
            assert os.path.isfile(target), (page.name, href)


def test_long_table_threshold_consistent():
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        for m in re.finditer(r'<div class="tw"([^>]*)>(.*?)</table>', text, re.S):
            rows = m.group(2).count("<tr")
            flagged = 'data-long-table="1"' in m.group(1)
            if rows >= 11:
                assert flagged, (page.name, rows)
            elif rows <= 9:
                assert not flagged, (page.name, rows)
