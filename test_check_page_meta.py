import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cpm", pathlib.Path(__file__).parent / "scripts" / "check_page_meta.py")
CPM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CPM)

GOOD = ('<html lang="en"><head><title>Example Page</title>'
        '<meta name="description" content="A measured example page.">'
        '<meta name="viewport" content="width=device-width, '
        'initial-scale=1"></head><body></body></html>')


def test_good_page():
    assert CPM.check_text(GOOD) == []


def test_missing_all():
    assert CPM.check_text("<html><head></head></html>") == [
        "line 1: <html> missing lang",
        "missing <title>",
        "missing <meta name='description'>",
        "missing <meta name='viewport'>",
    ]


def test_empty_title_and_bad_viewport():
    text = ('<html lang="en"><head><title>  </title>'
            '<meta name="description" content="x">'
            '<meta name="viewport" content="initial-scale=1">'
            '</head></html>')
    assert CPM.check_text(text) == [
        "line 1: empty <title>",
        "line 1: viewport lacks width=device-width: 'initial-scale=1'",
    ]


def test_invalid_lang_and_duplicate_description():
    text = ('<html lang="EN_us"><head><title>T</title>'
            '<meta name="description" content="one">'
            '<meta name="description" content="two">'
            '<meta name="viewport" content="width=device-width">'
            '</head></html>')
    assert CPM.check_text(text) == [
        "line 1: invalid lang 'EN_us'",
        "line 1: duplicate <meta name='description'>",
    ]


def test_check_file(tmp_path):
    p = tmp_path / "page.html"
    p.write_text("<html></html>")
    assert CPM.check_file(p)[0].startswith(f"{p}: line 1: <html> missing lang")


def test_main_live_site():
    assert CPM.main([]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
