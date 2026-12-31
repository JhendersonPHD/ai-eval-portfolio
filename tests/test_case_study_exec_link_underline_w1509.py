"""W1509: exec-summary links underline without hover; .tw scroll invariants hold.

Global a{text-decoration:none} made the "Next" outbound links colour-only;
touch has no hover, so they read as body text. The Wave 1509 block is
appended last in style.css so the underline wins the cascade.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
CS = ROOT / "site" / "case-studies"


def test_exec_summary_links_underlined_last_in_cascade():
    assert ".exec-summary a{text-decoration:underline;text-underline-offset:2px}" in CSS
    # appended after the global no-underline rule and after every other
    # exec-summary rule, so equal/lower specificity cannot override it
    assert CSS.rindex(".exec-summary a{text-decoration:underline") > CSS.rindex("a{color:var(--accent)")
    assert CSS.rindex(".exec-summary a{text-decoration:underline") > CSS.rindex(".exec-summary{max-width:68ch")


def test_every_case_study_exec_summary_has_a_link():
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == 6, [p.name for p in pages]
    for page in pages:
        blk = re.search(r'<section class="exec-summary".*?</section>',
                        page.read_text(encoding="utf-8"), re.S)
        assert blk, page.name
        assert len(re.findall(r'<a [^>]*href="[^"]+"', blk.group(0))) >= 1, page.name
        assert "Next:" in blk.group(0), page.name


def test_tw_mobile_scroll_invariants_still_present():
    assert ".tw{overflow-x:auto;-webkit-overflow-scrolling:touch" in CSS
    assert ".tw{scroll-margin-top:84px}" in CSS
    assert ".tw tbody th{position:sticky;left:0" in CSS
