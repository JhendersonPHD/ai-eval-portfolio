import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_bottomline_mobile_w407 import check_css, check_page, main  # noqa: E402

CSS_GOOD = ("@media (max-width:640px){"
            ".exec-summary>p:first-of-type{font-size:16.5px;line-height:1.6}}")
PAGE_GOOD = ('<section class="exec-summary"><h2 id="exec">In 15 seconds</h2>'
             '<p><strong>Bottom line:</strong> verdict first.</p></section>'
             '<div class="tw" tabindex="0" role="region" aria-label="Proof table"></div>')


def test_css_lead_size_present():
    assert check_css(CSS_GOOD) == []


def test_css_body_size_drifts():
    css = "@media (max-width:640px){.exec-summary>p:first-of-type{font-size:15.5px}}"
    assert check_css(css) == [
        "style.css: no max-width:640px .exec-summary>p:first-of-type rule at >=16px"]


def test_page_good():
    assert check_page(PAGE_GOOD) == []


def test_page_preamble_and_unnamed_region():
    issues = check_page(
        '<section class="exec-summary"><h2>x</h2><p>Preamble first.</p></section>'
        '<div class="tw" tabindex="0"></div>')
    assert "exec-summary first paragraph must lead with <strong>Bottom line:</strong>" in issues
    assert any("named scroll region" in i for i in issues)


def test_real_site_ok():
    assert main([]) == 0
