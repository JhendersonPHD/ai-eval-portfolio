import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_next_action_w410 import check_css, check_page, main  # noqa: E402

CSS_GOOD = ".exec-summary p.exec-next{border-left:3px solid var(--accent);padding-left:12px}"
PAGE_GOOD = ('<section class="exec-summary"><h2>x</h2>'
             '<p class="exec-next"><strong>Next:</strong> '
             '<a href="proof-matrix.html">proof matrix</a></p></section>')


def test_css_rule_present():
    assert check_css(CSS_GOOD) == []


def test_css_rule_missing():
    assert check_css(".exec-summary{max-width:68ch}") == [
        "style.css: no .exec-summary p.exec-next rail rule"]


def test_page_good():
    assert check_page(PAGE_GOOD) == []


def test_page_untagged_and_linkless():
    assert check_page('<section class="exec-summary"><h2>x</h2>'
                      '<p><strong>Next:</strong> do it</p></section>') == [
        "expected exactly one p.exec-next, found 0"]
    assert check_page('<section class="exec-summary"><h2>x</h2>'
                      '<p class="exec-next"><strong>Next:</strong> do it</p></section>') == [
        "p.exec-next must contain a link"]


def test_real_site_ok():
    assert main([]) == 0
