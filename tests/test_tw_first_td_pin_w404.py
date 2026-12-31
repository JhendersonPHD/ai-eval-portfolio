import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_tw_first_td_pin_w404 import check_css, check_page, main  # noqa: E402

CSS_GOOD = ("@media screen and (max-width:640px){"
            ".tw>table>tbody>tr>td:first-child{position:sticky;left:0;z-index:1;"
            "background:var(--panel);box-shadow:inset -1px 0 0 var(--line)}}")
PAGE_GOOD = ('<div class="tw" tabindex="0"><table><caption>Proof</caption>'
             '<tr><td>x</td></tr></table></div>')


def test_css_pin_present():
    assert check_css(CSS_GOOD) == []


def test_css_pin_missing():
    assert check_css(".tw{overflow-x:auto}") == [
        "style.css: no max-width:640px sticky-left .tw>table>tbody>tr>td:first-child pin"]


def test_page_good():
    assert check_page(PAGE_GOOD) == []


def test_page_unfocusable_and_uncaptioned():
    issues = check_page('<div class="tw"><table><tr><td>x</td></tr></table></div>')
    assert any("not keyboard-focusable" in i for i in issues)
    assert any("without <caption>" in i for i in issues)


def test_real_site_ok():
    assert main([]) == 0
