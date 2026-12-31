import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from md_table_lint import _split_row, lint_text, main  # noqa: E402

GOOD = """# Doc

| Name | Score |
|---|---|
| A | 1 |
| B \\| C | 2 |

```md
| fake | table |
|---|---|
| x |
```
"""


def test_good_table_and_fence_skipped():
    assert lint_text(GOOD) == []


def test_column_count_and_separator():
    text = ("| A | B |\n|---|---|\n| only-one |\n"
            "| A | B |\n|---|\n| x | y |\n")
    kinds = [(f["line"], f["kind"]) for f in lint_text(text)]
    assert kinds == [(3, "column_count"), (5, "separator")]


def test_code_pipe_and_split_row():
    text = "| A | B |\n|---|---|\n| `x|y` | 1 |\n"
    assert [f["kind"] for f in lint_text(text)] == ["code_pipe"]
    cells, pipes = _split_row(r"| a \| b | `c|d` |")
    assert cells == ["a | b", "`c|d`"] and pipes == 1


def test_frontmatter_skipped(tmp_path):
    doc = tmp_path / "d.md"
    doc.write_text("---\ntitle: x\n---\n| A |\n|---|\n| ok |\n")
    assert main([str(doc)]) == 0


def test_main_directory_and_bad_target(tmp_path):
    (tmp_path / "bad.md").write_text("| A | B |\n|---|---|\n| x |\n")
    assert main([str(tmp_path)]) == 1
    assert main([str(tmp_path / "missing.md")]) == 2
