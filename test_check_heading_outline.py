import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cho", pathlib.Path(__file__).parent / "scripts" / "check_heading_outline.py")
CHO = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHO)

GOOD = "<h1>Title</h1><h2>Section</h2><p>body</p>"


def test_clean_page_passes():
    assert CHO.check_page(GOOD) == []


def test_duplicate_h1_and_skip():
    issues = CHO.check_page("<h1>a</h1><h1>b</h1><h3>c</h3>")
    assert any("h1 count is 2" in i for i in issues)
    assert any("h1 -> h3" in i for i in issues)


def test_empty_heading_flagged_with_line():
    issues = CHO.check_page("<h1>Title</h1>\n<h2>   </h2>\n<h2><span></span></h2>")
    assert sum(1 for i in issues if i.startswith("empty heading")) == 2
    assert any("(line 2)" in i for i in issues)


def test_nested_markup_heading_counts_as_text():
    assert CHO.check_page("<h1><span>Real</span> Title</h1>") == []


def test_exec_summary_ordering_same_line():
    bad = '<h1>a</h1><h2>b</h2><section class="exec-summary"><p>x</p></section>'
    assert any("after the first" in i for i in CHO.check_page(bad))
    good = '<h1>a</h1><section class="exec-summary"><p>x</p></section><h2>b</h2>'
    assert CHO.check_page(good) == []


def test_main_recurses_and_exempts_shell(tmp_path, capsys):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "bad.html").write_text(
        "<h1>a</h1><h3>skip</h3>", encoding="utf-8")
    (tmp_path / "page.html").write_text("<p>shell</p>", encoding="utf-8")
    assert CHO.main(["--root", str(tmp_path)]) == 1
    assert "sub/bad.html" in capsys.readouterr().out


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
