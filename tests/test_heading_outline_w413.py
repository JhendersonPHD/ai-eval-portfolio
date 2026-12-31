import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_heading_outline_w413 import check_page, main  # noqa: E402

GOOD = ('<h1>Title</h1><h2>Section</h2>'
        '<section class="exec-summary" aria-labelledby="exec" id="exec-summary">'
        '<h2 id="exec">Executive summary</h2><p>x</p></section>')


def test_good():
    assert check_page(GOOD) == []


def test_two_h1_and_skip():
    assert check_page('<h1>a</h1><h1>b</h1><h3>c</h3>') == [
        "expected exactly one h1, found 2", "heading level skip: h1 -> h3",
        "no <section class=exec-summary>"]


def test_missing_exec_id():
    assert check_page('<h1>a</h1><section class="exec-summary">'
                      '<h2>Executive summary</h2></section>') == [
        'exec-summary has no <h2 id="exec"> for aria-labelledby']


def test_real_site_ok():
    assert main([]) == 0
