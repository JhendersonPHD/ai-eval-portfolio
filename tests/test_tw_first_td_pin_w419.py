import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_tw_first_td_pin_w419 import check_css, check_first_cells, main  # noqa: E402

GOOD_CSS = ("@media (max-width:640px){\n"
            ".tw tbody th{position:sticky;left:0;z-index:1}\n"
            ".tw tbody td:first-child{position:sticky;left:0;z-index:1}\n}")


def test_good_css_passes():
    assert check_css(GOOD_CSS) == []


def test_missing_td_pin_flagged():
    css = "@media (max-width:640px){\n.tw tbody th{position:sticky;left:0}\n}"
    assert check_css(css) == ["mobile block lacks .tw tbody td:first-child sticky-left pin"]


def test_no_media_block():
    assert check_css(".tw{overflow-x:auto}") == ["no @media (max-width:640px) block in style.css"]


def test_real_site_ok():
    assert main([]) == 0
    root = Path(__file__).resolve().parents[1]
    assert check_first_cells(root) == []
