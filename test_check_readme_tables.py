import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "crt", pathlib.Path(__file__).parent / "scripts" / "check_readme_tables.py")
CRT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CRT)

GOOD = "| A | B |\n|---|---|\n| 1 | 2 |\n"


def test_good_table():
    assert CRT.check_text(GOOD) == []


def test_ragged_row_and_empty_cell():
    text = "| A | B |\n|---|---|\n| 1 |\n| 2 |  |\n"
    assert CRT.check_text(text) == [
        "line 3: row has 1 column(s), header has 2",
        "line 4: empty cell 2",
    ]


def test_empty_header_and_separator_mismatch():
    text = "| A |  |\n|---|\n| 1 | 2 |\n"
    assert CRT.check_text(text) == [
        "line 2: separator has 1 column(s), header has 2",
        "line 1: empty header cell 2",
    ]


def test_alignment_delimiters_and_no_outer_pipes():
    text = "A | B\n:---|---:\n1 | 2\n"
    assert CRT.check_text(text) == []


def test_fenced_code_ignored():
    text = "```md\n| A | B |\n|---|---|\n| 1 |\n```\n" + GOOD
    assert CRT.check_text(text) == []


def test_escaped_and_code_pipes_do_not_split():
    text = ("| A | B |\n|---|---|\n"
            "| `a|b` | c\\|d |\n")
    assert CRT.check_text(text) == []


def test_check_file(tmp_path):
    p = tmp_path / "README.md"
    p.write_text("| A | B |\n|---|---|\n| 1 |\n")
    assert CRT.check_file(p) == [
        f"{p}: line 3: row has 1 column(s), header has 2"]


def test_main_live_readme():
    assert CRT.main([]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
