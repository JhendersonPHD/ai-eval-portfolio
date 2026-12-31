"""Wave 995 pins: table-scroll CSS coverage checker."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from check_table_scroll_css_w995 import check_page, wrapper_classes  # noqa: E402


def test_wrapper_classes_extracted():
    html = '<div class="foo-table-scroll" tabindex="0"><table></table></div>'
    assert wrapper_classes(html) == {"foo-table-scroll"}


def test_inline_rule_passes(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(
        '<style>.foo-table-scroll{overflow-x:auto}</style>'
        '<div class="foo-table-scroll" tabindex="0"><table></table></div>')
    assert check_page(page) == []


def test_missing_rule_fails(tmp_path):
    page = tmp_path / "p.html"
    page.write_text('<div class="foo-table-scroll" tabindex="0"><table></table></div>')
    assert check_page(page) == ["p.html: .foo-table-scroll has no CSS rule"]


def test_rule_without_overflow_x_fails(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(
        '<style>.foo-table-scroll{width:100%}</style>'
        '<div class="foo-table-scroll" tabindex="0"><table></table></div>')
    assert check_page(page) == ["p.html: .foo-table-scroll rule lacks overflow-x"]


def test_linked_css_rule_passes(tmp_path):
    (tmp_path / "p.css").write_text(".foo-table-scroll{overflow-x:auto}")
    page = tmp_path / "p.html"
    page.write_text(
        '<link rel="stylesheet" href="p.css">'
        '<div class="foo-table-scroll" tabindex="0"><table></table></div>')
    assert check_page(page) == []
