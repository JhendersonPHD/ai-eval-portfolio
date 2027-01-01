import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from code_block_theme import (  # noqa: E402
    CodeBlockError, format_highlight_spec, highlight_lines, is_highlighted,
    parse_highlight_spec, render_code_block, render_theme_css,
)

CODE = "import os\n\ndef run():\n    return os.getcwd()\nprint(run())"


def test_parse_and_format_round_trip():
    assert parse_highlight_spec("1,3-5, 9,3") == [1, 3, 4, 5, 9]
    assert parse_highlight_spec([5, 1, 3, 4]) == [1, 3, 4, 5]
    assert format_highlight_spec([9, 5, 3, 4, 1]) == "1,3-5,9"
    assert format_highlight_spec([2]) == "2"
    assert format_highlight_spec([1, 2]) == "1-2"
    assert format_highlight_spec("1,3-5,9") == "1,3-5,9"
    assert is_highlighted(4, "3-5") and not is_highlighted(2, "3-5")
    assert is_highlighted(2, [2])


def test_parse_rejects_bad_specs():
    for bad in ("", "  ", "0", "-1", "5-3", "1-", "-3", "a", "1,,2", "1.5", "1-2-3"):
        with pytest.raises(CodeBlockError):
            parse_highlight_spec(bad)
    with pytest.raises(CodeBlockError):
        parse_highlight_spec("6", max_lines=5)
    with pytest.raises(CodeBlockError):
        parse_highlight_spec(42)
    with pytest.raises(CodeBlockError):
        format_highlight_spec([])
    with pytest.raises(CodeBlockError):
        format_highlight_spec([0])


def test_highlight_lines_validates_against_code_length():
    result = highlight_lines(CODE, "1,4")
    assert [(n, h) for n, _, h in result] == [
        (1, True), (2, False), (3, False), (4, True), (5, False)]
    assert result[1][1] == ""  # blank line preserved
    with pytest.raises(CodeBlockError):
        highlight_lines(CODE, "6")  # only 5 lines
    with pytest.raises(CodeBlockError):
        highlight_lines("GlassThorn snippet", "1")
    with pytest.raises(CodeBlockError):
        highlight_lines(42, "1")


def test_render_code_block_escaped_with_theme():
    out = render_code_block("x = '<b>'\nprint(x)", "2", language="python", theme="dark")
    assert '<pre class="code-block"><code class="language-python">' in out
    assert "x = &#x27;&lt;b&gt;&#x27;" in out
    assert '<span class="code-line hl" data-line="2">print(x)</span>' in out
    assert '<span class="code-line" data-line="1">' in out
    css = render_theme_css("dark")
    assert ".code-block .hl" in css and "#0d1117" in css
    assert "#f6f8fa" in render_theme_css("light")
    with pytest.raises(CodeBlockError):
        render_code_block("x", "1", theme="neon")
    with pytest.raises(CodeBlockError):
        render_code_block("x", "1", language="py thon")
