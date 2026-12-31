import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_heading_first_w401 import check_page, main  # noqa: E402

GOOD = ('<section class="exec-summary"><h2>In 60 seconds</h2>'
        '<p><strong>Bottom line:</strong> 498 checks.</p></section>'
        '<div class="tw" tabindex="0" role="region" aria-label="t"><table><tr><td>x</td></tr></table></div>')


def test_good_page_passes():
    assert check_page(GOOD) == []


def test_paragraph_before_heading_drifts():
    bad = GOOD.replace("<h2>In 60 seconds</h2><p>", "<p>lead</p><h2>In 60 seconds</h2><p>")
    assert check_page(bad) == ["exec-summary heading must be the first element (before any <p>)"]


def test_h3_heading_drifts():
    assert check_page(GOOD.replace("<h2>", "<h3>").replace("</h2>", "</h3>")) == [
        "exec-summary must have exactly one <h2> heading, found ['h3']"]


def test_wrapper_with_spacer_drifts():
    bad = GOOD.replace('aria-label="t"><table>', 'aria-label="t"><span></span><table>')
    assert any("does not open with <table>" in i for i in check_page(bad))


def test_real_site_ok():
    assert main([]) == 0
