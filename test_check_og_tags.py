import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cot", pathlib.Path(__file__).parent / "scripts" / "check_og_tags.py")
COT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COT)

_GOOD = """<html><head>
<title>Eval Lab | Jonathon Henderson</title>
<meta property="og:title" content="Eval Lab">
<meta property="og:description" content="A lab.">
<meta property="og:type" content="website">
<meta property="og:url" content="https://example.com/lab.html">
<link rel="canonical" href="https://example.com/lab.html">
</head></html>"""


def test_good_page_clean():
    assert COT.check_text(_GOOD, "lab.html") == []


def test_missing_and_empty():
    issues = COT.check_text("<html><head><title>T</title></head></html>",
                            "bare.html")
    assert "bare.html: missing og:title" in issues
    assert "bare.html: missing og:description" in issues
    assert "bare.html: missing og:type" in issues
    assert "bare.html: missing og:url" in issues
    assert "bare.html: missing canonical link" in issues


def test_url_parity_and_type():
    bad = _GOOD.replace('content="https://example.com/lab.html">\n<link',
                        'content="https://example.com/other.html">\n<link')
    bad = bad.replace('content="website"', 'content="book"')
    issues = COT.check_text(bad, "lab.html")
    assert any("og:url" in i and "!=" in i for i in issues)
    assert any("og:type 'book'" in i for i in issues)


def test_title_prefix_and_duplicate():
    bad = _GOOD.replace('content="Eval Lab"', 'content="Unrelated Title"')
    assert any("not a prefix" in i for i in COT.check_text(bad, "lab.html"))
    dup = _GOOD.replace("</head>",
                        '<meta property="og:title" content="Eval Lab">'
                        "</head>")
    assert any("duplicate og:title (2x)" in i for i in COT.check_text(dup, "x"))


def test_main_live_site():
    assert COT.main([]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
