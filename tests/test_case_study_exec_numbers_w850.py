"""W850: every number in a case-study exec-summary also appears in the body.

Exec summaries are the 15-second read; a number that only exists there is
unverifiable. This pins exec-summary claims to the page's own evidence
(tables, prose, JSON-LD) so a headline edit cannot drift from the data.
"""
import re
from pathlib import Path

CS_DIR = Path(__file__).resolve().parents[1] / "site" / "case-studies"
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?(?:/\d[\d,]*)?")


def _exec_and_body(html):
    m = re.search(r'<section class="exec-summary".*?</section>', html, re.S)
    assert m, "exec-summary missing"
    body = html[m.end():]
    return m.group(0), body


def test_exec_summary_numbers_grounded_in_body():
    pages = sorted(CS_DIR.glob("*.html"))
    assert pages, "no case-study pages"
    for page in pages:
        exec_html, body = _exec_and_body(page.read_text(encoding="utf-8"))
        exec_text = re.sub(r"<[^>]+>", " ", exec_html)
        body_text = re.sub(r"<[^>]+>", " ", body)
        # strip the exec-summary's own numbers from consideration only if
        # they reappear later; every distinct number must reappear.
        missing = sorted({n for n in NUM.findall(exec_text) if n not in body_text})
        assert not missing, f"{page.name}: exec numbers not in body: {missing}"


def test_exec_summary_has_next_and_boundary():
    for page in sorted(CS_DIR.glob("*.html")):
        exec_html, _ = _exec_and_body(page.read_text(encoding="utf-8"))
        assert "Next:" in exec_html, page.name
        assert "Boundary:" in exec_html, page.name
